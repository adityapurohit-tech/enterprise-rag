def infer_required_clauses(query: str) -> set:
    q = query.lower()

    if "start date" in q or "policy start" in q or "effective date" in q:
        return {"policy_start_date"}

    if "waiting period" in q:
        return {"waiting_period"}

    if "covered" in q or "coverage" in q or "surgery" in q:
        return {"conditions", "exclusions"}

    if "limit" in q or "maximum" in q:
        return {"limits"}

    # fallback: conservative
    return {
        "policy_start_date",
        "waiting_period",
        "conditions",
        "exclusions",
        "limits",
    }
