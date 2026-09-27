def build_citations(docs: list[dict]) -> list[dict]:
    """Source-level citations for every chunk the model was shown, in rank order."""
    return [
        {
            "ref": f"S{i}",
            "source": d["metadata"]["source"],
            "page": d["metadata"]["page"],
            "chunk_id": d["chunk_id"],
            "scores": d.get("scores", {}),
        }
        for i, d in enumerate(docs, start=1)
    ]
