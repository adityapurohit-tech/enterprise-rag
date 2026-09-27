"""
PostgreSQL access layer: document/chunk metadata and the audit trail.

All writes that must succeed or fail together run in one transaction
(psycopg's `with conn.transaction()`), so a crash mid-ingest can never leave
chunks pointing at a missing document, or an audit row without its sources.
"""
import logging
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from backend.config.settings import DATABASE_URL

logger = logging.getLogger(__name__)
SCHEMA_SQL = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")

_pool: ConnectionPool | None = None


def get_pool() -> ConnectionPool | None:
    """Lazily open a small connection pool. Returns None when no database is configured."""
    global _pool
    if not DATABASE_URL:
        return None
    if _pool is None:
        _pool = ConnectionPool(DATABASE_URL, min_size=1, max_size=5, timeout=5,
                               kwargs={"row_factory": dict_row}, open=True)
    return _pool


def is_enabled() -> bool:
    return get_pool() is not None


def init_schema():
    with get_pool().connection() as conn:
        conn.execute(SCHEMA_SQL)


def sync_documents(documents: list[dict], chunks: list[dict]):
    """
    Replace document + chunk metadata to mirror the freshly built FAISS index.
    One transaction: readers see either the old catalogue or the new one, never a mix.
    documents: [{"source", "sha256", "page_count"}]
    """
    chunks_by_source: dict[str, list[dict]] = {}
    for c in chunks:
        chunks_by_source.setdefault(c["metadata"]["source"], []).append(c)

    with get_pool().connection() as conn, conn.transaction():
        # Documents no longer on disk are removed; their chunks cascade.
        conn.execute("DELETE FROM documents WHERE NOT (source = ANY(%s))",
                     ([d["source"] for d in documents],))

        for doc in documents:
            doc_chunks = chunks_by_source.get(doc["source"], [])
            document_id = conn.execute(
                """
                INSERT INTO documents (source, sha256, page_count, chunk_count)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (source) DO UPDATE
                   SET sha256 = EXCLUDED.sha256, page_count = EXCLUDED.page_count,
                       chunk_count = EXCLUDED.chunk_count, ingested_at = now()
                RETURNING document_id
                """,
                (doc["source"], doc["sha256"], doc["page_count"], len(doc_chunks)),
            ).fetchone()["document_id"]

            conn.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO chunks (chunk_id, document_id, page, chunk_index, char_count) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    [(c["chunk_id"], document_id, c["metadata"]["page"], c["metadata"]["chunk_index"],
                      len(c["content"])) for c in doc_chunks],
                )


def write_audit(record: dict):
    """Insert one audit row and its ranked sources atomically."""
    with get_pool().connection() as conn, conn.transaction():
        conn.execute(
            """
            INSERT INTO query_audit (request_id, query_sha256, query_chars, domain, risk_level,
                                     decision, root_cause, faithfulness, latency_ms, generator, cached)
            VALUES (%(request_id)s, %(query_sha256)s, %(query_chars)s, %(domain)s, %(risk_level)s,
                    %(decision)s, %(root_cause)s, %(faithfulness)s, %(latency_ms)s, %(generator)s, %(cached)s)
            """,
            record,
        )
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO audit_sources (request_id, rank, chunk_id) VALUES (%s, %s, %s)",
                [(record["request_id"], rank, chunk_id) for rank, chunk_id in enumerate(record["sources"], start=1)],
            )


def list_documents() -> list[dict]:
    with get_pool().connection() as conn:
        return conn.execute(
            "SELECT source, chunk_count AS chunks, page_count AS pages, ingested_at "
            "FROM documents ORDER BY source"
        ).fetchall()


def audit_summary() -> dict:
    """Reporting queries behind the Audit tab."""
    with get_pool().connection() as conn:
        by_decision = conn.execute(
            """
            SELECT decision,
                   COUNT(*)                                                     AS requests,
                   ROUND(AVG(latency_ms), 1)                                    AS avg_latency_ms,
                   ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY latency_ms)::numeric, 1)
                                                                                AS p95_latency_ms,
                   ROUND(AVG(faithfulness), 3)                                  AS avg_faithfulness
            FROM query_audit
            GROUP BY decision
            ORDER BY requests DESC
            """
        ).fetchall()

        root_causes = conn.execute(
            """
            SELECT cause, COUNT(*) AS occurrences
            FROM query_audit, UNNEST(root_cause) AS cause
            GROUP BY cause
            ORDER BY occurrences DESC
            """
        ).fetchall()

        top_documents = conn.execute(
            """
            SELECT d.source,
                   COUNT(*)                              AS citations,
                   RANK() OVER (ORDER BY COUNT(*) DESC)  AS rank
            FROM audit_sources s
            JOIN chunks    c ON c.chunk_id    = s.chunk_id
            JOIN documents d ON d.document_id = c.document_id
            GROUP BY d.source
            ORDER BY citations DESC
            """
        ).fetchall()

        recent = conn.execute(
            """
            SELECT a.request_id, a.created_at, a.domain, a.risk_level, a.decision,
                   a.root_cause, a.faithfulness, a.latency_ms, a.cached,
                   COALESCE(string_agg(s.chunk_id, ', ' ORDER BY s.rank), '') AS sources
            FROM query_audit a
            LEFT JOIN audit_sources s ON s.request_id = a.request_id
            GROUP BY a.request_id
            ORDER BY a.created_at DESC
            LIMIT 15
            """
        ).fetchall()

    return {"by_decision": by_decision, "root_causes": root_causes,
            "top_documents": top_documents, "recent": recent}


def close_pool():
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None
