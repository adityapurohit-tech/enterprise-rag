from backend.config.settings import ENABLE_EXTRACTIVE_FALLBACK


def should_allow_fallback(decision: dict, domain: str) -> bool:
    """
    Extractive fallback is allowed only when a generated answer was blocked
    for quality reasons. Refusals for safety (clinical advice, injection)
    never fall back - those questions must not be answered at all.
    """
    return (
        ENABLE_EXTRACTIVE_FALLBACK
        and decision["status"] == "BLOCK"
        and domain != "clinical_advice"
    )
