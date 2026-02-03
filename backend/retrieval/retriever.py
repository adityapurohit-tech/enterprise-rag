class HybridRetriever:
    def __init__(self, vector_store, keyword_retriever):
        self.vector_store = vector_store
        self.keyword = keyword_retriever

    def retrieve(self, query, domain=None, top_k=5):
        dense = self.vector_store.similarity_search(query, top_k)
        sparse = self.keyword.search(query, top_k)
        merged = { (d["metadata"]["source"], d["metadata"]["page"]): d for d in dense + sparse }
        return list(merged.values())[:top_k]
