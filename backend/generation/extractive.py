from backend.config.settings import EXTRACTIVE_MIN_SIMILARITY
from backend.evaluation.grounding import split_sentences, content_tokens
from backend.storage.embedder import embed


def extract_answer(query: str, docs: list[dict], max_sentences: int = 1) -> dict | None:
    """
    Deterministic fallback: return the source sentences most similar to the
    query, verbatim. No generation means nothing can be hallucinated.
    Returns None when no sentence is relevant enough - the caller then blocks.
    """
    # Whole sentences (not split at ";") so the quoted passage reads naturally.
    candidates = [(s, d) for d in docs for s in split_sentences(d["content"], split_semicolons=False)]
    if not candidates:
        return None

    query_tokens = content_tokens(query)
    sims = embed([s for s, _ in candidates]) @ embed([query])[0]
    ranked = sorted(range(len(candidates)), key=lambda i: sims[i], reverse=True)

    picked = []
    best = float(sims[ranked[0]])
    for i in ranked[:max_sentences]:
        sentence, doc = candidates[i]
        # Must be semantically close, share a content word with the query,
        # and (for extra sentences) be nearly as relevant as the best one.
        if (sims[i] >= EXTRACTIVE_MIN_SIMILARITY and sims[i] >= best - 0.08
                and query_tokens & content_tokens(sentence)):
            picked.append((sentence, doc, float(sims[i])))

    if not picked:
        return None

    return {
        "answer": " ".join(s for s, _, _ in picked),
        "passages": [
            {
                "text": s,
                "similarity": round(score, 3),
                "citation": {"source": d["metadata"]["source"], "page": d["metadata"]["page"], "chunk_id": d["chunk_id"]},
            }
            for s, d, score in picked
        ],
    }
