import re


def infer_required_clauses(query: str) -> set:
    """
    Which companion clauses must an answer to this query mention?

    The factual part of an answer is verified by grounding. Completeness
    catches answers that are true but misleading by omission: "yes, it's
    covered" without the conditions and exclusions that apply.
    """
    q = query.lower()

    # "maximum coverage limit" is a factual lookup, not a coverage decision.
    if "limit" in q or "maximum" in q:
        return set()

    if re.search(r"\b(covered|cover|surgery|reimburs)", q):
        return {"conditions", "exclusions"}

    return set()
