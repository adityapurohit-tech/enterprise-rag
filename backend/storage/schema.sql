-- PostgreSQL schema: document metadata + immutable audit trail.
-- Vectors live in FAISS; PostgreSQL holds the structured, relational data
-- that needs constraints, transactions and SQL reporting.

-- One row per ingested source document.
CREATE TABLE IF NOT EXISTS documents (
    document_id  SERIAL PRIMARY KEY,
    source       TEXT        NOT NULL UNIQUE,
    sha256       CHAR(64)    NOT NULL,          -- detects changed files on re-ingest
    page_count   INT         NOT NULL CHECK (page_count >= 0),
    chunk_count  INT         NOT NULL CHECK (chunk_count >= 0),
    ingested_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One row per chunk in the FAISS index; deleting a document cascades to its chunks.
CREATE TABLE IF NOT EXISTS chunks (
    chunk_id     TEXT PRIMARY KEY,              -- same id as in the FAISS store
    document_id  INT  NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    page         INT  NOT NULL,
    chunk_index  INT  NOT NULL,
    char_count   INT  NOT NULL,
    UNIQUE (document_id, page, chunk_index)
);

-- One row per answered request. Never updated or deleted by the application.
CREATE TABLE IF NOT EXISTS query_audit (
    request_id    TEXT PRIMARY KEY,
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    query_sha256  CHAR(64)      NOT NULL,       -- raw query not stored (may contain PHI)
    query_chars   INT           NOT NULL,
    domain        TEXT          NOT NULL,
    risk_level    TEXT          NOT NULL,
    decision      TEXT          NOT NULL CHECK (decision IN ('ALLOW', 'BLOCK', 'NOT_FOUND')),
    root_cause    TEXT[]        NOT NULL,
    faithfulness  NUMERIC(4, 3),
    latency_ms    NUMERIC(10, 1) NOT NULL,
    generator     TEXT
);
-- Added with the Redis answer cache: was this result served from cache?
ALTER TABLE query_audit ADD COLUMN IF NOT EXISTS cached BOOLEAN NOT NULL DEFAULT FALSE;
CREATE INDEX IF NOT EXISTS idx_query_audit_created_at ON query_audit (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_query_audit_decision   ON query_audit (decision);

-- Which chunks each answer was built from, in rank order.
-- chunk_id is deliberately NOT a foreign key: audit history must survive
-- re-ingestion, when old chunks are deleted and replaced.
CREATE TABLE IF NOT EXISTS audit_sources (
    request_id  TEXT     NOT NULL REFERENCES query_audit(request_id) ON DELETE CASCADE,
    rank        SMALLINT NOT NULL,
    chunk_id    TEXT     NOT NULL,
    PRIMARY KEY (request_id, rank)
);
CREATE INDEX IF NOT EXISTS idx_audit_sources_chunk ON audit_sources (chunk_id);
