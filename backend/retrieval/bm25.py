import re

from rank_bm25 import BM25Okapi


def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


class KeywordRetriever:
    """BM25 (a TF-IDF-family ranking function) for exact-term matches embeddings can miss."""

    def __init__(self, documents: list[dict]):
        self.docs = documents
        self.bm25 = BM25Okapi([tokenize(d["content"]) for d in documents])

    def search(self, query: str, k: int = 5) -> list[tuple[int, float]]:
        """Returns (document index, BM25 score), best first; zero-score docs dropped."""
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [(i, float(scores[i])) for i in ranked[:k] if scores[i] > 0]
