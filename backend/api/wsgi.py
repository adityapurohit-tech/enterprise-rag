"""WSGI entry point for gunicorn: gunicorn "backend.api.wsgi:app"."""
from backend.api.app import create_app

app = create_app()
