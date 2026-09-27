from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

from backend.config.settings import EMBEDDING_MODEL


@lru_cache(maxsize=1)
def get_model() -> SentenceTransformer:
    # Shared by retrieval and grounding so the model is loaded only once.
    return SentenceTransformer(EMBEDDING_MODEL)


def embed(texts: list[str]) -> np.ndarray:
    """L2-normalised float32 embeddings, so inner product == cosine similarity."""
    return get_model().encode(
        texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
    ).astype("float32")
