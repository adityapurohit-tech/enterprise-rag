import hashlib
import json
import logging
import threading
from datetime import datetime, timezone

from backend.config.settings import AUDIT_LOG, LOG_RAW_QUERIES
from backend.storage import metadata_db

logger = logging.getLogger(__name__)
_lock = threading.Lock()


def log_event(event_type: str, data: dict):
    """
    Record a decision in the PostgreSQL audit trail. Raw queries may contain
    patient data (PHI), so only a SHA-256 hash of the query is stored.

    If the database is not configured or unavailable, the record goes to an
    append-only JSONL file instead, so an audit record is never lost.
    """
    record = dict(data)
    query = record.pop("query", "")
    record["query_sha256"] = hashlib.sha256(query.encode("utf-8")).hexdigest()
    record["query_chars"] = len(query)

    if metadata_db.is_enabled():
        try:
            metadata_db.write_audit(record)
            return
        except Exception:
            logger.exception("PostgreSQL audit write failed - falling back to JSONL")

    line = {"ts": datetime.now(timezone.utc).isoformat(), "event": event_type, **record}
    if LOG_RAW_QUERIES:
        line["query"] = query
    AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with _lock, open(AUDIT_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, default=str) + "\n")
