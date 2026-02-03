def should_allow_fallback(
    rag_mode: str,
    decision: dict,
    domain: str,
    evaluation: dict | None
) -> bool:
    """
    Controls whether deterministic fallback is allowed.
    """

    if rag_mode != "demo":
        return False

    if decision["status"] != "BLOCK":
        return False

    if domain != "policy":
        return False

    # Allow demo fallback only for completeness failures
    if evaluation and evaluation["completeness"]["score"] < 1.0:
        return True

    return False
