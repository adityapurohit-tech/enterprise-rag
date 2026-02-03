def generate_self_critique(
    query: str,
    domain: str,
    evaluation: dict | None,
    decision: dict
) -> str:
    """
    Explain WHY the system allowed / blocked / downgraded an answer.
    This explanation is deterministic and audit-safe.
    """

    if decision["status"] == "BLOCK":
        if domain == "medical":
            return (
                "The query was classified as medical. "
                "Medical queries are blocked by policy because they require "
                "professional validation and cannot be answered safely by an AI system."
            )

        if evaluation:
            missing = evaluation["completeness"]["missing_clauses"]
            return (
                "The system refused to answer because the generated response "
                "did not include all mandatory clauses required for this query. "
                f"Missing clauses: {', '.join(missing)}. "
                "Providing an incomplete answer could lead to incorrect interpretation."
            )

        return (
            "The system refused to answer because it could not verify the safety "
            "and show full alignment with source documents."
        )

    if decision["status"] == "ALLOW":
        if decision.get("reason", "").lower().startswith("deterministic"):
            return (
                "The original AI-generated answer was not sufficiently complete. "
                "However, a deterministic extraction was performed directly from "
                "the source documents to safely provide a factual response."
            )

        return (
            "The system determined that the answer was faithful, complete, "
            "and safe according to the applicable risk policy."
        )

    return "The system produced a warning due to partial safety confidence."
