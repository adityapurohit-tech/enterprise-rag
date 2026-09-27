"""
Central configuration. Every tunable threshold lives here so that
safety behaviour is reviewable in one place (and overridable via env vars).
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# --- Paths ---
RAW_DOCS_DIR = ROOT / "data" / "raw_docs"
INDEX_DIR = ROOT / "data" / "index"
EVAL_DIR = ROOT / "data" / "eval"
AUDIT_LOG = ROOT / "logs" / "audit.jsonl"
FRONTEND_DIR = ROOT / "frontend"

# --- Ingestion ---
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 600))        # characters
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 100))  # characters

# --- Retrieval ---
TOP_K = int(os.getenv("TOP_K", 4))
RRF_K = 60  # standard Reciprocal Rank Fusion constant
# If the best dense (cosine) match is below this, we return NOT_FOUND
# *before* calling the LLM. Calibrated on the demo corpus: answerable
# questions scored >= 0.47, unanswerable ones <= 0.34 (see scripts/run_eval.py).
MIN_RETRIEVAL_SCORE = float(os.getenv("MIN_RETRIEVAL_SCORE", 0.40))

# --- Generation ---
LLM_BACKEND = os.getenv("LLM_BACKEND", "local")  # "local" | "claude"
LOCAL_MODEL = os.getenv("LOCAL_MODEL", "google/flan-t5-base")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5")
MAX_CONTEXT_CHARS = int(os.getenv("MAX_CONTEXT_CHARS", 2200))

# --- Grounding (hallucination detection) ---
# A claim is supported if its best evidence sentence is semantically close
# OR lexically covers the claim, AND every number in it exists in the sources.
CLAIM_SEMANTIC_THRESHOLD = float(os.getenv("CLAIM_SEMANTIC_THRESHOLD", 0.70))
CLAIM_LEXICAL_THRESHOLD = float(os.getenv("CLAIM_LEXICAL_THRESHOLD", 0.75))

# --- Fallback ---
# When a generated answer fails grounding, return verbatim source sentences
# instead (never generated text). Disable to make the system block instead.
ENABLE_EXTRACTIVE_FALLBACK = os.getenv("ENABLE_EXTRACTIVE_FALLBACK", "true").lower() == "true"
EXTRACTIVE_MIN_SIMILARITY = float(os.getenv("EXTRACTIVE_MIN_SIMILARITY", 0.45))

# --- PostgreSQL (document metadata + audit trail) ---
# e.g. postgresql://rag_admin:secret@localhost:5432/enterprise_rag
# If unset or unreachable, the audit trail falls back to logs/audit.jsonl.
DATABASE_URL = os.getenv("DATABASE_URL")

# --- Redis (answer cache + rate limiting) ---
# e.g. redis://:secret@localhost:6379/0 . If unset or unreachable, the app
# runs without caching or rate limiting (fails open for availability).
REDIS_URL = os.getenv("REDIS_URL")
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", 3600))
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", 30))

# --- Security / privacy ---
MAX_QUERY_CHARS = 1000
# Healthcare queries can contain PHI; by default the audit log stores a hash.
LOG_RAW_QUERIES = os.getenv("LOG_RAW_QUERIES", "false").lower() == "true"
