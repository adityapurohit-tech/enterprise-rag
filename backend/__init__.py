import os
from pathlib import Path

from dotenv import load_dotenv

# Local secrets and connection strings live in .env (git-ignored), never in code.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

# Models are downloaded once (ingestion / Docker build). At runtime, use the
# local cache only, so startup never stalls on network calls to the HF Hub.
# Set RAG_OFFLINE=0 for the very first run on a new machine.
if os.getenv("RAG_OFFLINE", "1") == "1":
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
