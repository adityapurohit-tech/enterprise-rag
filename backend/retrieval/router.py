def detect_query_domain(query: str) -> str:
    q = query.lower()
    if "dosage" in q or "medicine" in q:
        return "medical"
    if "policy" in q or "covered" in q:
        return "policy"
    return "general"
