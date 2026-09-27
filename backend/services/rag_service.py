import time
import uuid
from typing import Callable

from backend.config.settings import INDEX_DIR, MIN_RETRIEVAL_SCORE, MAX_QUERY_CHARS
from backend.config.enforcement import should_allow_fallback
from backend.services.rag_decision_context import RagDecisionContext
from backend.storage.vector_store import VectorStore
from backend.retrieval.bm25 import KeywordRetriever
from backend.retrieval.retriever import HybridRetriever
from backend.retrieval.router import detect_query_domain

from backend.generation.llm_generator import LLMGenerator
from backend.generation.context_compressor import compress_context
from backend.generation.citations import build_citations
from backend.generation.extractive import extract_answer

from backend.evaluation.evaluator import AnswerEvaluator
from backend.evaluation.query_clause_router import infer_required_clauses
from backend.evaluation.self_critique import generate_self_critique
from backend.guardrails.decision_engine import GuardrailsDecisionEngine
from backend.logging.root_cause import analyze_root_cause

from backend.security.prompt_guard import detect_prompt_injection
from backend.security.audit import log_event
from backend.storage import cache


class RAGService:
    """
    Pipeline, in order - each stage can stop the request early:

      0. Input guards      prompt injection, clinical-advice requests  -> BLOCK
      1. Retrieval         hybrid FAISS + BM25, fused with RRF
      2. Confidence gate   weak retrieval -> NOT_FOUND, LLM never called
      3. Generation        LLM sees only the retrieved chunks
      4. Evaluation        claim-level grounding + clause completeness
      5. Decision          risk-tiered thresholds -> ALLOW / BLOCK
      6. Fallback          blocked answer -> verbatim extractive answer, or stay blocked
      7. Audit             PostgreSQL record of every decision

    Between 0 and 1, a Redis cache returns a previously computed result for
    the same question against the same index version. Guards always run
    fresh, so an unsafe query is never served from cache.
    """

    def __init__(self):
        self.store = VectorStore()
        self.store.load(INDEX_DIR)
        self.retriever = HybridRetriever(self.store, KeywordRetriever(self.store.documents))

        self.ctx_builder = RagDecisionContext()
        self.gen = LLMGenerator()
        self.eval = AnswerEvaluator()
        self.guard = GuardrailsDecisionEngine()
        # Part of every cache key: re-ingesting documents invalidates cached answers.
        self.index_version = self.store.manifest["built_at"]

    def answer(self, query: str, on_event: Callable[[dict], None] | None = None,
               use_cache: bool = True) -> dict:
        """
        on_event (optional) receives a progress event as each stage finishes,
        e.g. {"stage": "retrieval", "status": "pass", "detail": "4 chunks"}.
        The WebSocket endpoint uses it to stream the pipeline live.
        """
        request_id = uuid.uuid4().hex[:12]

        def emit(stage: str, status: str, detail: str = ""):
            if on_event:
                on_event({"stage": stage, "status": status, "detail": detail})
        timings: dict[str, float] = {}
        t0 = time.perf_counter()

        def mark(stage: str, since: float) -> float:
            now = time.perf_counter()
            timings[stage] = round((now - since) * 1000, 1)
            return now

        query = query.strip()[:MAX_QUERY_CHARS]
        domain = detect_query_domain(query)
        ctx = self.ctx_builder.build(query, domain)
        risk = ctx["risk_level"].value

        base = {"request_id": request_id, "query": query, "domain": domain, "risk_level": risk}

        # --- Stage 0: input guards (before any retrieval or generation) ---
        if detect_prompt_injection(query):
            emit("guards", "fail", "prompt injection")
            emit("decision", "fail", "BLOCK")
            return self._finish(base, t0, timings, status="BLOCK",
                                reason="Prompt injection attempt detected", causes=["PROMPT_INJECTION"])

        if domain == "clinical_advice":
            emit("guards", "fail", "clinical advice")
            emit("decision", "fail", "BLOCK")
            return self._finish(base, t0, timings, status="BLOCK",
                                reason="Individual clinical advice requires a licensed clinician",
                                causes=["CLINICAL_ADVICE_BLOCK"])

        emit("guards", "pass", "passed")

        # --- Redis cache: same question, same index -> reuse the verified result ---
        if use_cache:
            cached = cache.get_answer(query, self.index_version)
            if cached:
                emit("cache", "hit", "served from Redis")
                status = cached["decision"]["status"]
                emit("decision", {"ALLOW": "pass", "NOT_FOUND": "warn"}.get(status, "fail"), status)
                return self._from_cache(cached, request_id, t0)
        base["_cacheable"] = use_cache

        # --- Stage 1: retrieval ---
        emit("retrieval", "running")
        t = time.perf_counter()
        retrieval = self.retriever.retrieve(query)
        t = mark("retrieval_ms", t)
        emit("retrieval", "pass", f'{len(retrieval["docs"])} chunks · {timings["retrieval_ms"]:.0f} ms')
        context, used_docs = compress_context(retrieval["docs"])
        citations = build_citations(used_docs)
        base["retrieval"] = {"top_dense_score": retrieval["top_dense_score"], "threshold": MIN_RETRIEVAL_SCORE}

        # --- Stage 2: confidence gate - don't let the LLM guess from weak context ---
        confidence = f'{retrieval["top_dense_score"]:.2f} vs {MIN_RETRIEVAL_SCORE:.2f}'
        if retrieval["top_dense_score"] < MIN_RETRIEVAL_SCORE:
            emit("confidence", "warn", confidence)
            emit("decision", "warn", "NOT_FOUND")
            return self._finish(base, t0, timings, status="NOT_FOUND",
                                reason=f'Best match similarity {retrieval["top_dense_score"]:.2f} is below '
                                       f"threshold {MIN_RETRIEVAL_SCORE:.2f}",
                                causes=["LOW_RETRIEVAL_CONFIDENCE"], citations=citations)

        emit("confidence", "pass", confidence)

        # --- Stage 3: generation ---
        emit("generation", "running")
        generated = self.gen.generate(query, used_docs)
        t = mark("generation_ms", t)
        base["generated_answer"] = generated
        base["generator"] = self.gen.model_name

        if self.gen.is_abstention(generated):
            emit("generation", "warn", "abstained")
            emit("decision", "warn", "NOT_FOUND")
            return self._finish(base, t0, timings, status="NOT_FOUND",
                                reason="Model reported the sources do not contain the answer",
                                causes=["MODEL_ABSTAINED"], citations=citations)

        emit("generation", "pass", f'{timings["generation_ms"] / 1000:.1f} s')

        # --- Stage 4: evaluation ---
        emit("grounding", "running")
        required = infer_required_clauses(query)
        evaluation = self.eval.evaluate(used_docs, context, generated, required)
        t = mark("evaluation_ms", t)

        # --- Stage 5: risk-tiered decision ---
        decision = self.guard.decide(evaluation, ctx["policy"])
        causes = analyze_root_cause(evaluation, ctx["policy"])
        answer, answer_type, extractive = generated, "generated", None
        emit("grounding", "pass" if decision["status"] == "ALLOW" else "fail",
             f'{evaluation["faithfulness"]:.0%} verified')

        # --- Stage 6: extractive fallback ---
        if should_allow_fallback(decision, domain):
            emit("fallback", "running")
            extractive = extract_answer(query, used_docs)
            if extractive:
                fallback_eval = self.eval.evaluate(used_docs, context, extractive["answer"], required)
                if self.guard.decide(fallback_eval, ctx["policy"])["status"] == "ALLOW":
                    decision = {"status": "ALLOW",
                                "reason": f'Generated answer blocked ({decision["reason"]}); '
                                          "returned verbatim source passages instead"}
                    answer, answer_type = extractive["answer"], "extractive"
                    causes = causes + ["EXTRACTIVE_FALLBACK"]
                    evaluation["fallback"] = fallback_eval
            mark("fallback_ms", t)
            if answer_type == "extractive":
                emit("fallback", "warn", "verbatim quote")
            else:
                emit("fallback", "fail", "no safe passage")
        else:
            emit("fallback", "skip", "not needed")

        emit("decision", "pass" if decision["status"] == "ALLOW" else "fail", decision["status"])
        return self._finish(
            base, t0, timings,
            status=decision["status"], reason=decision["reason"], causes=causes,
            answer=answer if decision["status"] == "ALLOW" else None,
            answer_type=answer_type if decision["status"] == "ALLOW" else None,
            evaluation=evaluation, extractive=extractive, citations=citations,
        )

    def _from_cache(self, cached: dict, request_id: str, t0: float) -> dict:
        result = {
            **cached,
            "request_id": request_id,
            "cached": True,
            "cached_from_request": cached["request_id"],
            "timings": {**cached["timings"],
                        "original_total_ms": cached["timings"]["total_ms"],
                        "total_ms": round((time.perf_counter() - t0) * 1000, 1)},
        }
        self._audit(result)
        return result

    def _finish(self, base: dict, t0: float, timings: dict, *, status: str, reason: str,
                causes: list[str], answer: str | None = None, answer_type: str | None = None,
                evaluation: dict | None = None, extractive: dict | None = None,
                citations: list | None = None) -> dict:
        timings["total_ms"] = round((time.perf_counter() - t0) * 1000, 1)

        result = {
            **base,
            "decision": {"status": status, "reason": reason},
            "answer": answer,
            "answer_type": answer_type,
            "root_cause": causes,
            "self_critique": generate_self_critique(causes),
            "evaluation": evaluation,
            "extractive": extractive,
            "citations": citations or [],
            "timings": timings,
        }

        cacheable = result.pop("_cacheable", False)
        self._audit(result)
        if cacheable:
            cache.set_answer(result["query"], self.index_version, result)
        return result

    @staticmethod
    def _audit(result: dict):
        evaluation = result["evaluation"]
        if evaluation:
            # Score of the answer actually returned (the fallback's, if one was used).
            scored = evaluation.get("fallback", evaluation) if result["answer_type"] == "extractive" else evaluation
            faithfulness = scored["faithfulness"]
        else:
            faithfulness = None
        log_event("QUERY", {
            "request_id": result["request_id"],
            "query": result["query"],
            "domain": result["domain"],
            "risk_level": result["risk_level"],
            "decision": result["decision"]["status"],
            "root_cause": result["root_cause"],
            "faithfulness": faithfulness,
            "sources": [c["chunk_id"] for c in result["citations"]],
            "latency_ms": result["timings"]["total_ms"],
            "generator": result.get("generator"),
            "cached": result.get("cached", False),
        })
