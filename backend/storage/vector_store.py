import json
from datetime import datetime, timezone
from pathlib import Path

import faiss
import numpy as np

from backend.config.settings import EMBEDDING_MODEL
from backend.storage.embedder import embed


class VectorStore:
    """
    FAISS index over chunk embeddings.

    IndexFlatIP on normalised vectors = exact cosine search. At this corpus
    size exact search is fast; for millions of chunks this would swap to an
    approximate index (IVF / HNSW) behind the same interface.
    """

    def __init__(self):
        self.documents: list[dict] = []
        self.index: faiss.Index | None = None

    def build(self, chunks: list[dict]):
        self.documents = chunks
        vectors = embed([c["content"] for c in chunks])
        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)

    def save(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(directory / "index.faiss"))
        (directory / "chunks.json").write_text(json.dumps(self.documents, indent=2), encoding="utf-8")
        (directory / "manifest.json").write_text(json.dumps({
            "embedding_model": EMBEDDING_MODEL,
            "dimension": self.index.d,
            "chunk_count": len(self.documents),
            "built_at": datetime.now(timezone.utc).isoformat(),
        }, indent=2), encoding="utf-8")

    def load(self, directory: Path):
        manifest_path = directory / "manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError(f"No index at {directory}. Run: python -m scripts.ingest_docs")

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        # Querying an index with a different embedding model silently returns garbage.
        if manifest["embedding_model"] != EMBEDDING_MODEL:
            raise RuntimeError(
                f'Index built with {manifest["embedding_model"]}, but {EMBEDDING_MODEL} is configured. Re-run ingestion.'
            )

        self.index = faiss.read_index(str(directory / "index.faiss"))
        self.documents = json.loads((directory / "chunks.json").read_text(encoding="utf-8"))
        self.manifest = manifest

    def search(self, query_vec: np.ndarray, k: int) -> list[tuple[int, float]]:
        """Returns (document index, cosine similarity), best first."""
        scores, ids = self.index.search(query_vec.reshape(1, -1), min(k, len(self.documents)))
        return [(int(i), float(s)) for i, s in zip(ids[0], scores[0]) if i != -1]

    def cosine(self, query_vec: np.ndarray, doc_idx: int) -> float:
        return float(np.dot(self.index.reconstruct(doc_idx), query_vec))
