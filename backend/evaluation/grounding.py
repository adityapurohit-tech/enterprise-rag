"""
Claim-level grounding check - the core hallucination detector.

1. Split the answer into claims (sentences).
2. Split the retrieved chunks into evidence sentences.
3. For each claim find the best evidence sentence, scored two ways:
     - semantic: cosine similarity of embeddings (catches paraphrase)
     - lexical:  share of the claim's content words present in the evidence
4. Separately, every number in the claim (dates, amounts, durations, doses)
   must appear somewhere in the retrieved context. A fabricated number is
   the most dangerous hallucination in regulated domains, so it is a hard fail.

A claim is SUPPORTED if (semantic >= threshold OR lexical >= threshold)
AND it contains no unsupported numbers. Each supported claim carries its
citation and the verbatim evidence sentence, so a reviewer can verify it.
"""
import re

import numpy as np

from backend.config.settings import CLAIM_SEMANTIC_THRESHOLD, CLAIM_LEXICAL_THRESHOLD
from backend.storage.embedder import embed

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "of", "to", "in", "on", "for",
    "and", "or", "by", "with", "as", "at", "this", "that", "these", "those", "it", "its", "from",
    "under", "any", "all", "will", "shall", "must", "can", "may", "has", "have", "had", "which",
    "who", "what", "when", "per", "their", "there", "than", "into", "also", "such", "be",
}

NUMBER_RE = re.compile(r"\d+(?:[.,/:-]\d+)*")
CITATION_MARKER_RE = re.compile(r"\s*\[S?\d+\]")


def normalize_number(raw: str) -> str:
    n = raw.replace(",", "").rstrip(".")
    if n.isdigit():
        return n.lstrip("0") or "0"  # "01" and "1" are the same day
    return n


def extract_numbers(text: str) -> set[str]:
    return {normalize_number(m) for m in NUMBER_RE.findall(text)}


def content_tokens(text: str) -> set[str]:
    tokens = re.findall(r"\w+", text.lower())
    return {normalize_number(t) if t.isdigit() else t for t in tokens if t not in STOPWORDS}


ABBREVIATIONS = ("mr.", "mrs.", "ms.", "dr.", "no.", "st.", "vs.", "e.g.", "i.e.", "approx.")


def split_sentences(text: str, min_chars: int = 3, split_semicolons: bool = True) -> list[str]:
    boundary = r"(?<=[.!?;])\s+|\n+" if split_semicolons else r"(?<=[.!?])\s+|\n+"
    parts = [p.strip(" -•*\t") for p in re.split(boundary, text)]
    merged: list[str] = []
    for part in parts:
        # Re-join splits made after abbreviations like "Mr." or "No."
        if merged and merged[-1].lower().endswith(ABBREVIATIONS):
            merged[-1] = f"{merged[-1]} {part}"
        elif part:
            merged.append(part)
    return [m for m in merged if len(m) >= min_chars]


def split_claims(answer: str) -> list[str]:
    # min_chars=1: short answers like "24" or "No" are still claims to verify.
    claims = [CITATION_MARKER_RE.sub("", s).rstrip(" .") for s in split_sentences(answer, min_chars=1)]
    return [c for c in claims if content_tokens(c)]


def check_grounding(answer: str, docs: list[dict]) -> dict:
    claims = split_claims(answer or "")
    evidence = [(sent, doc) for doc in docs for sent in split_sentences(doc["content"])]

    if not claims or not evidence:
        return {"faithfulness": 0.0, "claims": [], "unsupported_numbers": [],
                "note": "No verifiable claims in answer" if not claims else "No evidence retrieved"}

    context_numbers = set().union(*(extract_numbers(d["content"]) for d in docs))
    similarities = embed(claims) @ embed([e[0] for e in evidence]).T  # (claims x evidence)

    results, all_unsupported_numbers = [], []
    for ci, claim in enumerate(claims):
        claim_tokens = content_tokens(claim)
        lexical = np.array([
            len(claim_tokens & content_tokens(sent)) / len(claim_tokens) for sent, _ in evidence
        ])
        combined = similarities[ci] + lexical
        best = int(np.argmax(combined))

        semantic_score = float(similarities[ci][best])
        lexical_score = float(lexical[best])
        missing_numbers = sorted(extract_numbers(claim) - context_numbers)
        all_unsupported_numbers.extend(missing_numbers)

        supported = (
            (semantic_score >= CLAIM_SEMANTIC_THRESHOLD or lexical_score >= CLAIM_LEXICAL_THRESHOLD)
            and not missing_numbers
        )
        sent, doc = evidence[best]
        results.append({
            "claim": claim,
            "supported": supported,
            "semantic_score": round(semantic_score, 3),
            "lexical_score": round(lexical_score, 3),
            "unsupported_numbers": missing_numbers,
            "evidence": sent,  # verbatim from source
            "citation": {
                "source": doc["metadata"]["source"],
                "page": doc["metadata"]["page"],
                "chunk_id": doc["chunk_id"],
            },
        })

    supported_count = sum(r["supported"] for r in results)
    return {
        "faithfulness": round(supported_count / len(results), 3),
        "claims": results,
        "unsupported_numbers": sorted(set(all_unsupported_numbers)),
    }
