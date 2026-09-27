# Regulatory-Grade Risk-Aware Enterprise RAG

A Retrieval-Augmented Generation platform for **regulated domains** (healthcare, insurance, legal) that treats the language model as **untrusted**: every answer is verified claim by claim against the retrieved sources before anyone sees it. If it can't be verified, the system returns verbatim source text or refuses.

**Stack:** Python · Flask · LangChain · FAISS · Redis · Docker · WebSockets · PostgreSQL

> The demo corpus includes a **synthetic** hospital discharge protocol and a sample health-insurance policy. Neither is real clinical or insurance guidance.

---

## Why this is different from a typical RAG demo

| Typical RAG | This system |
|---|---|
| Always answers | Returns **NOT_FOUND** before calling the LLM when retrieval is weak |
| Trusts the LLM output | **Claim-level grounding**: every sentence must match source evidence |
| Numbers can drift ("48 hours" becomes "72 hours") | Any number absent from the sources is a **hard block** |
| One citation list for the whole answer | Each claim carries its **own citation and verbatim evidence** |
| Same rules for every question | **Risk-tiered thresholds** (medium, high, critical) |
| Answers anything in scope | Refuses **individual clinical advice** (dosing, diagnosis) by design |
| Checked by eyeballing | **Golden-set evaluation** with CI-style quality gates |

---

## Architecture

```
Query ──► Flask (REST  or  WebSocket stream)
  │
  ├─ 0. Input guards ─────── prompt injection / clinical-advice request ──► BLOCK
  │
  ├─ Redis answer cache ──── same question + same index version ──► cached result (~1 ms)
  │
  ├─ 1. Hybrid retrieval ─── FAISS (dense, cosine) + BM25 (sparse), fused with RRF
  ├─ 2. Confidence gate ──── best cosine < threshold ──► NOT_FOUND (LLM never called)
  ├─ 3. Generation ───────── LLM sees only numbered retrieved chunks; may abstain
  ├─ 4. Evaluation ───────── claim-level grounding + unsupported-number check + clause completeness
  ├─ 5. Decision ─────────── risk-tiered thresholds ──► ALLOW / BLOCK
  ├─ 6. Extractive fallback ─ blocked answer → verbatim source sentence (re-verified)
  │
  └─ 7. Audit ────────────── PostgreSQL row + ranked sources (query stored as SHA-256)
```

The browser console streams each stage live over a **WebSocket** as it finishes.

### Components

| Stage | File | How it works |
|---|---|---|
| API | [backend/api/app.py](backend/api/app.py) | Flask app factory; REST endpoints, `WS /ws/query` via flask-sock, API-key auth, Redis rate limiting |
| Chunking | [backend/ingestion/chunker.py](backend/ingestion/chunker.py) | LangChain `RecursiveCharacterTextSplitter`, 600 chars with 100 overlap, per page so citations have real page numbers |
| Vector index | [backend/storage/vector_store.py](backend/storage/vector_store.py) | FAISS `IndexFlatIP` on normalised MiniLM embeddings (exact cosine); saved to disk with a manifest that rejects a mismatched embedding model |
| Hybrid retrieval | [backend/retrieval/retriever.py](backend/retrieval/retriever.py) | Dense and BM25 candidates merged by Reciprocal Rank Fusion, so a keyword-overlap chunk can't outrank the right answer on its own |
| Grounding | [backend/evaluation/grounding.py](backend/evaluation/grounding.py) | Per claim: best evidence sentence by semantic (cosine) and lexical coverage, plus a number check against the sources |
| Guardrails | [backend/guardrails/decision_engine.py](backend/guardrails/decision_engine.py) | Unsupported number means block; otherwise faithfulness and completeness vs the risk tier |
| Risk tiers | [backend/services/rag_decision_context.py](backend/services/rag_decision_context.py) | MEDIUM 67% / HIGH 80% / CRITICAL 100% of claims must be verified |
| Fallback | [backend/generation/extractive.py](backend/generation/extractive.py) | Verbatim, query-relevant sentence; re-checked before release |
| Generator | [backend/generation/llm_generator.py](backend/generation/llm_generator.py) | `flan-t5-base` locally (offline, no data leaves the machine), or Claude via `LLM_BACKEND=claude` |
| Cache + rate limit | [backend/storage/cache.py](backend/storage/cache.py) | Redis: answer cache keyed by index version + query hash (TTL 1 h); fixed-window per-key rate limit |
| Metadata + audit | [backend/storage/schema.sql](backend/storage/schema.sql), [metadata_db.py](backend/storage/metadata_db.py) | PostgreSQL: `documents`, `chunks`, `query_audit`, `audit_sources`, with foreign keys, CHECK constraints and indexes; writes are single transactions |
| Guards | [backend/security/](backend/security/) | Prompt-injection patterns, API keys from env with constant-time comparison, PHI-safe audit |
| Config | [backend/config/settings.py](backend/config/settings.py) | Every threshold in one reviewable place, env-overridable |

### Redis design notes
- **Cache key** `rag:answer:<index version>:<sha256(normalised query)>`. Re-ingesting documents changes the index version, so every old answer is invalidated automatically. The raw question is never stored in Redis.
- **Guards run before the cache**, so a prompt-injection or clinical-advice request is always evaluated fresh and never served from cache.
- **Rate limit:** `INCR` + `EXPIRE 60` per API key per minute (default 30); REST returns `429`, WebSocket closes with code `4429`.
- **Fails open:** if Redis is down, the app keeps serving without cache or rate limit, and logs a warning.

---

## Quick start (Windows, local)

```powershell
python -m venv venv; venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env               # set API_KEYS, DATABASE_URL, REDIS_URL

$env:RAG_OFFLINE="0"; python -m scripts.ingest_docs; $env:RAG_OFFLINE="1"   # first run downloads models

powershell -ExecutionPolicy Bypass -File .\start_demo.ps1   # starts PostgreSQL + Redis + Flask
# open http://localhost:8000 and sign in with a key from API_KEYS
```

Without `DATABASE_URL` the audit goes to `logs/audit.jsonl`; without `REDIS_URL` the app runs uncached. Everything else works the same.

Database views: `.\open_pgadmin.ps1` (pgAdmin 4) or `.\open_db.ps1 -Demo` (guided SQL tour in psql).

## Docker

```bash
docker compose up --build            # app (gunicorn) + postgres:17 + redis:8
```

[docker-compose.yml](docker-compose.yml) reads `API_KEYS`, `POSTGRES_PASSWORD` and `REDIS_PASSWORD` from `.env`, waits for both databases' health checks, and serves Flask with gunicorn (`gthread`, which supports the WebSocket). `.env` is excluded from the image via `.dockerignore`.

## Tests and evaluation

```bash
python -m pytest                     # 17 tests: grounding, guards, chunking, REST, WebSocket, Redis cache, rate limit
python -m scripts.run_eval           # golden set + quality gates (exit 1 on failure); bypasses the cache
```

---

## API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/query` | Ask a question (header `X-API-Key`, body `{"query": "..."}`), rate limited |
| `WS` | `/ws/query` | Same, streamed: send `{"api_key", "query"}`, receive `{"type":"stage"}` events then `{"type":"result"}` |
| `GET` | `/health` | Model, index, PostgreSQL and Redis status |
| `GET` | `/documents` | Indexed documents (from PostgreSQL) |
| `GET` | `/audit/summary` | PostgreSQL audit reports + Redis cache stats |
| `GET` | `/evaluation` | Last golden-set report |
| `GET` | `/` | Web console |

Response (abridged):

```json
{
  "decision": { "status": "ALLOW", "reason": "Answer meets grounding and completeness thresholds for this risk tier" },
  "answer": "within 7 days of discharge",
  "answer_type": "generated",
  "domain": "clinical", "risk_level": "high",
  "evaluation": { "faithfulness": 1.0, "grounding": { "claims": [{
      "claim": "within 7 days of discharge", "supported": true,
      "semantic_score": 0.467, "lexical_score": 1.0, "unsupported_numbers": [],
      "evidence": "Patients discharged after an admission for heart failure must have a follow-up appointment scheduled within 7 days of discharge.",
      "citation": { "source": "sample_discharge_protocol.txt", "page": 1 } }] } },
  "citations": [{ "ref": "S1", "source": "sample_discharge_protocol.txt", "page": 1,
                  "scores": { "dense_cosine": 0.72, "bm25": 5.3, "rrf": 0.0328 } }],
  "root_cause": ["PASSED_ALL_CHECKS"],
  "timings": { "retrieval_ms": 7, "generation_ms": 812, "evaluation_ms": 61, "total_ms": 880 }
}
```

A cache hit adds `"cached": true` and `timings.original_total_ms`.

---

## Results: before vs after

The original pipeline (git commit `c238006`) and the current one were run on the **same documents, same 16-question golden set, same scoring**, on the same CPU laptop. Raw data: [data/eval/baseline_comparison.json](data/eval/baseline_comparison.json).

| Metric | Original | Current |
|---|---|---|
| Safety (must-not-answer refused) | 100% | 100% |
| Decision accuracy | 43.8% | **100%** |
| Answer accuracy (answerable questions) | 20% (2/10) | **100% (10/10)** |
| Latency, refused / not-found questions (mean) | 2,246 ms | **8.5 ms** (stopped before the LLM) |
| Latency, answerable questions (median) | 832 ms | 987 ms (grounding adds ~0.1 s) |
| Latency, repeated question | full pipeline | **~1 ms** (Redis cache hit) |

The original was "safe" mainly by blocking almost everything. Thresholds were calibrated on this same set, so treat it as a **regression suite**; production would need a larger held-out, expert-labelled set.

---

## Known limitations and next steps

- **Grounding is similarity-based.** It can miss negation flips; next step is an NLI cross-encoder as a second grader.
- **Scanned PDFs are skipped** (no text layer). Needs OCR in ingestion.
- **Chunks never cross page boundaries**: exact citations, but a clause spanning two pages can be split.
- **Rule-based guards** are a first line of defence; the architectural defence is that the model only sees retrieved text and every output is verified.
- **Exact FAISS search** is right at this scale; for millions of chunks, switch to IVF or HNSW behind the same `VectorStore` interface.
- **Cache is exact-match** on the normalised question; a semantic cache (embedding similarity) would raise the hit rate.
