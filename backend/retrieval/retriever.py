from backend.config.settings import TOP_K, RRF_K
from backend.storage.embedder import embed


class HybridRetriever:
    """
    Dense (FAISS) + sparse (BM25) retrieval merged with Reciprocal Rank Fusion.

    RRF uses rank positions, not raw scores, so a keyword-heavy chunk that
    ranks first on BM25 but poorly on meaning can't dominate on its own -
    it has to be supported by the semantic ranking too.
    """

    def __init__(self, vector_store, keyword_retriever):
        self.vector_store = vector_store
        self.keyword = keyword_retriever

    def retrieve(self, query: str, top_k: int = TOP_K) -> dict:
        query_vec = embed([query])[0]
        candidates = top_k * 2
        dense = self.vector_store.search(query_vec, candidates)
        sparse = self.keyword.search(query, candidates)

        fused: dict[int, dict] = {}
        for rank, (idx, score) in enumerate(dense):
            entry = fused.setdefault(idx, {"rrf": 0.0, "bm25_score": 0.0})
            entry["rrf"] += 1 / (RRF_K + rank + 1)
            entry["dense_rank"] = rank + 1
        for rank, (idx, score) in enumerate(sparse):
            entry = fused.setdefault(idx, {"rrf": 0.0, "bm25_score": 0.0})
            entry["rrf"] += 1 / (RRF_K + rank + 1)
            entry["bm25_score"] = score
            entry["bm25_rank"] = rank + 1

        ranked = sorted(fused.items(), key=lambda kv: kv[1]["rrf"], reverse=True)[:top_k]

        results = []
        for idx, entry in ranked:
            doc = self.vector_store.documents[idx]
            results.append({
                **doc,
                "scores": {
                    "rrf": round(entry["rrf"], 5),
                    "dense_cosine": round(self.vector_store.cosine(query_vec, idx), 4),
                    "bm25": round(entry["bm25_score"], 3),
                    "dense_rank": entry.get("dense_rank"),
                    "bm25_rank": entry.get("bm25_rank"),
                },
            })

        return {
            "docs": results,
            # Confidence signal for the NOT_FOUND gate: best semantic match anywhere.
            "top_dense_score": round(dense[0][1], 4) if dense else 0.0,
        }
