FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

# CPU-only torch keeps the image small (no CUDA libraries).
COPY requirements.txt .
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install -r requirements.txt

COPY . .

# Download the embedding + generation models at build time so the
# container starts offline and fast.
RUN RAG_OFFLINE=0 python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')" \
 && RAG_OFFLINE=0 python -c "from transformers import pipeline; pipeline('text2text-generation', model='google/flan-t5-base')"

EXPOSE 8000

# On start: build the FAISS index and sync metadata to PostgreSQL, then serve.
# One worker (models are large), threads for concurrent requests and WebSockets.
CMD python -m scripts.ingest_docs && \
    gunicorn "backend.api.wsgi:app" --bind 0.0.0.0:8000 --worker-class gthread --workers 1 --threads 8 --timeout 120
