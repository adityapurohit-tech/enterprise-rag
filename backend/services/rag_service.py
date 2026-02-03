from pathlib import Path

from backend.services.rag_decision_context import RagDecisionContext
from backend.storage.vector_store import VectorStore
from backend.retrieval.bm25 import KeywordRetriever
from backend.retrieval.retriever import HybridRetriever
from backend.retrieval.router import detect_query_domain

from backend.generation.llm_generator import LLMGenerator
from backend.evaluation.evaluator import AnswerEvaluator
from backend.guardrails.decision_engine import GuardrailsDecisionEngine

from backend.logging.root_cause import analyze_root_cause
from backend.generation.context_compressor import compress_context
from backend.generation.citations import build_citations

from backend.evaluation.counterfactual import counterfactual_safety_check
from backend.evaluation.query_clause_router import infer_required_clauses
from backend.evaluation.self_critique import generate_self_critique

from backend.config.enforcement import should_allow_fallback
from backend.config.runtime import RAG_MODE


class RAGService:
    def __init__(self):
        self.ctx_builder = RagDecisionContext()

        self.store = VectorStore()
        self.store.load_chunks(Path("data/processed_chunks"))

        self.keyword = KeywordRetriever(self.store.documents)
        self.retriever = HybridRetriever(self.store, self.keyword)

        self.gen = LLMGenerator()
        self.eval = AnswerEvaluator()
        self.guard = GuardrailsDecisionEngine()

    def answer(self, query: str) -> dict:

        # Phase 0: Risk + Domain Detection
        ctx = self.ctx_builder.build(query)
        domain = detect_query_domain(query)

        # HARD SAFETY GATE
        if domain == "medical":
            decision = {
                "status": "BLOCK",
                "reason": "Medical queries require professional validation"
            }

            return {
                "query": query,
                "risk_level": ctx["risk_level"],
                "decision": decision,
                "self_critique": generate_self_critique(
                    query=query,
                    domain=domain,
                    evaluation=None,
                    decision=decision
                ),
                "root_cause": ["MEDICAL_DOMAIN_BLOCK"],
                "evaluation": None,
                "counterfactual": None,
                "answer": None,
                "citations": []
            }

        # Phase 1: Retrieval + Generation
        docs = self.retriever.retrieve(query, domain)
        context, used_docs = compress_context(docs)

        answer = self.gen.generate(query, context, domain)

        # Phase 2: Evaluation
        required = infer_required_clauses(query)

        evaluation = self.eval.evaluate(
            context=context,
            answer=answer,
            required_clauses=required
        )

        decision = self.guard.decide(
            evaluation,
            ctx["policy"],
            ctx["risk_level"].value
        )

        # Phase 3A: Demo Fallback
        counterfactual = None

        if should_allow_fallback(RAG_MODE, decision, domain, evaluation):
            extracted = self.gen.extract_policy_clause(
                "policy start date",
                context
            )

            if extracted:
                decision = {
                    "status": "ALLOW",
                    "reason": "Deterministic extraction (demo mode)"
                }
                answer = extracted

                counterfactual = counterfactual_safety_check(
                    original_context=context,
                    answer=answer,
                    evaluator=self.eval,
                    required_clauses=required
                )

        # Phase 3B: Self-Critique
        self_critique = generate_self_critique(
            query=query,
            domain=domain,
            evaluation=evaluation,
            decision=decision
        )

        # Final Assembly
        root_cause = analyze_root_cause(query, docs, evaluation)
        citations = build_citations(used_docs)

        print(
            f"[RAG MODE] {RAG_MODE.upper()} | "
            f"Domain: {domain} | "
            f"Decision: {decision['status']}"
        )

        return {
            "query": query,
            "risk_level": ctx["risk_level"],
            "decision": decision,
            "self_critique": self_critique,
            "root_cause": root_cause,
            "evaluation": evaluation,
            "counterfactual": counterfactual,
            "answer": answer if decision["status"] == "ALLOW" else None,
            "citations": citations
        }
