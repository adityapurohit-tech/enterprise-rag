"""
Redis: answer cache and per-key rate limiting.

Answer cache
  key   = rag:answer:<index version>:<sha256(normalised query)>
  value = the full JSON result, expiring after CACHE_TTL_SECONDS.
  The index version (FAISS manifest build time) is part of the key, so
  re-ingesting documents automatically invalidates every cached answer.
  The query is hashed, so no raw question (possible PHI) is stored in Redis.

Rate limiting
  Fixed one-minute window per API key: INCR a counter, EXPIRE it after 60 s,
  reject when it exceeds RATE_LIMIT_PER_MINUTE.

If Redis is unavailable the app keeps working without either feature,
because refusing all traffic when a cache is down would be worse.
"""
import hashlib
import json
import logging
import time

import redis

from backend.config.settings import REDIS_URL, CACHE_TTL_SECONDS, RATE_LIMIT_PER_MINUTE

logger = logging.getLogger(__name__)
_client: redis.Redis | None = None


def get_client() -> redis.Redis | None:
    global _client
    if not REDIS_URL:
        return None
    if _client is None:
        _client = redis.Redis.from_url(REDIS_URL, decode_responses=True,
                                       socket_timeout=1, socket_connect_timeout=1)
    return _client


def is_available() -> bool:
    client = get_client()
    if client is None:
        return False
    try:
        return bool(client.ping())
    except redis.RedisError:
        return False


def _normalise(query: str) -> str:
    return " ".join(query.lower().split())


def answer_key(query: str, index_version: str) -> str:
    digest = hashlib.sha256(_normalise(query).encode("utf-8")).hexdigest()
    return f"rag:answer:{index_version}:{digest}"


def get_answer(query: str, index_version: str) -> dict | None:
    client = get_client()
    if client is None:
        return None
    try:
        raw = client.get(answer_key(query, index_version))
        client.incr("rag:stats:hits" if raw else "rag:stats:misses")
        return json.loads(raw) if raw else None
    except redis.RedisError:
        logger.warning("Redis unavailable - cache lookup skipped")
        return None


def set_answer(query: str, index_version: str, result: dict):
    client = get_client()
    if client is None:
        return
    try:
        client.set(answer_key(query, index_version), json.dumps(result, default=str), ex=CACHE_TTL_SECONDS)
    except redis.RedisError:
        logger.warning("Redis unavailable - answer not cached")


def check_rate_limit(api_key: str) -> tuple[bool, int]:
    """Returns (allowed, requests made in the current minute)."""
    client = get_client()
    if client is None:
        return True, 0
    window = int(time.time() // 60)
    key = f"rag:ratelimit:{hashlib.sha256(api_key.encode()).hexdigest()[:16]}:{window}"
    try:
        pipe = client.pipeline()
        pipe.incr(key)
        pipe.expire(key, 60)
        count = pipe.execute()[0]
        return count <= RATE_LIMIT_PER_MINUTE, count
    except redis.RedisError:
        return True, 0


def stats() -> dict:
    client = get_client()
    if client is None:
        return {"status": "disabled"}
    try:
        hits, misses = client.mget("rag:stats:hits", "rag:stats:misses")
        hits, misses = int(hits or 0), int(misses or 0)
        return {
            "status": "connected",
            "cached_answers": sum(1 for _ in client.scan_iter("rag:answer:*", count=500)),
            "hits": hits,
            "misses": misses,
            "hit_rate": round(hits / (hits + misses), 3) if hits + misses else None,
            "ttl_seconds": CACHE_TTL_SECONDS,
            "rate_limit_per_minute": RATE_LIMIT_PER_MINUTE,
        }
    except redis.RedisError:
        return {"status": "unavailable"}
