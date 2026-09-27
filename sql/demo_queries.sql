-- Guided tour of the RAG platform's PostgreSQL database.
-- Run:  .\open_db.ps1 -Demo      (or inside psql:  \i sql/demo_queries.sql)

\echo '\n=== 1. Tables ==='
\dt

\echo '\n=== 2. chunks table: primary key, foreign key to documents, unique constraint ==='
\d chunks

\echo '\n=== 3. Documents in the knowledge base ==='
SELECT source, page_count, chunk_count, ingested_at::timestamp(0) AS ingested_at
FROM documents
ORDER BY source;

\echo '\n=== 4. JOIN + GROUP BY: chunks and pages per document ==='
SELECT d.source,
       COUNT(c.chunk_id)          AS chunks,
       COUNT(DISTINCT c.page)     AS pages_with_text,
       ROUND(AVG(c.char_count))   AS avg_chunk_chars
FROM documents d
LEFT JOIN chunks c ON c.document_id = d.document_id
GROUP BY d.source
ORDER BY chunks DESC;

\echo '\n=== 5. Audit trail: latest decisions (query stored only as a SHA-256 hash) ==='
SELECT created_at::timestamp(0) AS at, request_id, decision, domain, risk_level,
       faithfulness, latency_ms, root_cause,
       LEFT(query_sha256, 12) || '...' AS query_hash
FROM query_audit
ORDER BY created_at DESC
LIMIT 8;

\echo '\n=== 6. Aggregates: requests and latency percentiles per decision ==='
SELECT decision,
       COUNT(*)                                                             AS requests,
       ROUND(AVG(latency_ms), 1)                                            AS avg_ms,
       ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY latency_ms)::numeric, 1) AS p95_ms
FROM query_audit
GROUP BY decision
ORDER BY requests DESC;

\echo '\n=== 7. UNNEST an array column: why requests were blocked or allowed ==='
SELECT cause, COUNT(*) AS occurrences
FROM query_audit, UNNEST(root_cause) AS cause
GROUP BY cause
ORDER BY occurrences DESC;

\echo '\n=== 8. Window function: rank documents by how often answers cite them ==='
SELECT d.source,
       COUNT(*)                             AS citations,
       RANK() OVER (ORDER BY COUNT(*) DESC) AS rank
FROM audit_sources s
JOIN chunks    c ON c.chunk_id    = s.chunk_id
JOIN documents d ON d.document_id = c.document_id
GROUP BY d.source;

\echo '\n=== 9. Indexes supporting the reports ==='
SELECT tablename, indexname FROM pg_indexes WHERE schemaname = 'public' ORDER BY tablename, indexname;
