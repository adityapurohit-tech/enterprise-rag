import json
import numpy as np
from sentence_transformers import SentenceTransformer
from pathlib import Path

class VectorStore:
    def __init__(self):
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        self.documents = []
        self.embeddings = None

    def load_chunks(self, path: Path):
        for f in path.glob("*.json"):
            data = json.loads(f.read_text())
            self.documents.extend(data)
        self.embeddings = self.model.encode([d["content"] for d in self.documents])

    def similarity_search(self, query, k=5):
        q = self.model.encode([query])[0]
        sims = np.dot(self.embeddings, q)
        idx = sims.argsort()[-k:][::-1]
        return [self.documents[i] for i in idx]
