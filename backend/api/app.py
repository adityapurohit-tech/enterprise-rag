"""
Flask API: REST endpoints, a WebSocket that streams the pipeline live,
API-key auth, and Redis-backed rate limiting.

Run locally:   python -m backend.api.app            (http://localhost:8000)
Production:    gunicorn "backend.api.wsgi:app" --worker-class gthread --threads 8
"""
import atexit
import json
import logging
from functools import wraps

from flask import Flask, g, jsonify, request, send_from_directory
from flask_sock import Sock
from simple_websocket import ConnectionClosed

from backend.config.settings import FRONTEND_DIR, LLM_BACKEND, EVAL_DIR, MAX_QUERY_CHARS
from backend.security.auth import tier_for_key
from backend.services.rag_service import RAGService
from backend.storage import cache, metadata_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(rag: RAGService | None = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.json.sort_keys = False
    sock = Sock(app)

    # Load models and the FAISS index once, not per request.
    rag = rag or RAGService()
    if metadata_db.is_enabled():
        metadata_db.init_schema()
        atexit.register(metadata_db.close_pool)

    def require_api_key(rate_limited: bool = False):
        def decorator(view):
            @wraps(view)
            def wrapper(*args, **kwargs):
                key = request.headers.get("X-API-Key", "")
                tier = tier_for_key(key)
                if tier is None:
                    return jsonify(detail="Invalid API key"), 401
                if rate_limited:
                    allowed, count = cache.check_rate_limit(key)
                    if not allowed:
                        return jsonify(detail=f"Rate limit exceeded ({count} requests this minute)"), 429
                g.tier = tier
                return view(*args, **kwargs)
            return wrapper
        return decorator

    @app.get("/")
    def ui():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.get("/health")
    def health():
        return jsonify(
            status="ok",
            framework="flask",
            llm_backend=LLM_BACKEND,
            generator=rag.gen.model_name,
            database="postgresql" if metadata_db.is_enabled() else "disabled (JSONL audit)",
            cache="redis" if cache.is_available() else "disabled",
            index=rag.store.manifest,
        )

    @app.get("/whoami")
    @require_api_key()
    def whoami():
        return jsonify(tier=g.tier)

    @app.get("/documents")
    @require_api_key()
    def documents():
        if metadata_db.is_enabled():
            return jsonify(metadata_db.list_documents())
        counts: dict[str, int] = {}
        for d in rag.store.documents:
            counts[d["metadata"]["source"]] = counts.get(d["metadata"]["source"], 0) + 1
        return jsonify([{"source": s, "chunks": n} for s, n in sorted(counts.items())])

    @app.get("/evaluation")
    @require_api_key()
    def evaluation():
        report = EVAL_DIR / "last_report.json"
        if not report.exists():
            return jsonify(detail="No evaluation report. Run: python -m scripts.run_eval"), 404
        return jsonify(json.loads(report.read_text(encoding="utf-8")))

    @app.get("/audit/summary")
    @require_api_key()
    def audit_summary():
        if not metadata_db.is_enabled():
            return jsonify(detail="PostgreSQL not configured (set DATABASE_URL)"), 503
        return jsonify({**metadata_db.audit_summary(), "cache": cache.stats()})

    @app.post("/query")
    @require_api_key(rate_limited=True)
    def run_query():
        payload = request.get_json(silent=True) or {}
        query = str(payload.get("query", "")).strip()
        if not 3 <= len(query) <= MAX_QUERY_CHARS:
            return jsonify(detail=f"query must be 3-{MAX_QUERY_CHARS} characters"), 422
        result = rag.answer(query)
        result["access_tier"] = g.tier
        return jsonify(result)

    @sock.route("/ws/query")
    def ws_query(ws):
        """
        Streams pipeline progress live, then the final result.

        Protocol: client sends {"api_key": "...", "query": "..."} as the first
        message (the key is not put in the URL, where it would end up in logs).
        Server sends {"type": "stage", ...} per stage, then {"type": "result", "data": {...}}.
        """
        try:
            raw = ws.receive(timeout=30)
            if raw is None:
                ws.close(reason=4408, message="No query received")
                return
            msg = json.loads(raw)
            key = str(msg.get("api_key", ""))
            tier = tier_for_key(key)
            if tier is None:
                ws.close(reason=4401, message="Invalid API key")
                return
            if not cache.check_rate_limit(key)[0]:
                ws.close(reason=4429, message="Rate limit exceeded")
                return
            query = str(msg.get("query", "")).strip()
            if not 3 <= len(query) <= MAX_QUERY_CHARS:
                ws.close(reason=4400, message=f"Query must be 3-{MAX_QUERY_CHARS} characters")
                return

            # flask-sock runs each connection in its own thread, so the pipeline
            # can push each stage event straight to the client as it happens.
            def on_event(event: dict):
                ws.send(json.dumps({"type": "stage", **event}))

            result = rag.answer(query, on_event=on_event)
            result["access_tier"] = tier
            ws.send(json.dumps({"type": "result", "data": result}, default=str))
            ws.close()
        except ConnectionClosed:
            pass

    return app


if __name__ == "__main__":
    # Werkzeug's threaded server supports WebSockets; use gunicorn in the container.
    create_app().run(host="127.0.0.1", port=8000, threaded=True)
