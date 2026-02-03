from enum import Enum

class RiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

RISK_POLICIES = {
    RiskLevel.LOW: {"min_faithfulness": 0.4, "min_completeness": 0.4},
    RiskLevel.MEDIUM: {"min_faithfulness": 0.6, "min_completeness": 0.6},
    RiskLevel.HIGH: {"min_faithfulness": 0.8, "min_completeness": 0.8},
    RiskLevel.CRITICAL: {"min_faithfulness": 0.9, "min_completeness": 1.0},
}

REQUIRED_CLAUSE_KEYWORDS = {
    "policy_start_date": ["policy start date", "effective date", "start date"],
    "waiting_period": ["waiting period", "months", "years"],
    "conditions": ["subject to", "provided that", "only if"],
    "exclusions": ["not covered", "excluding"],
    "limits": ["maximum", "limit", "up to"]
}

class RagDecisionContext:
    def build(self, query: str) -> dict:
        q = query.lower()
        if "dosage" in q or "medicine" in q:
            risk = RiskLevel.CRITICAL
        elif "covered" in q:
            risk = RiskLevel.HIGH
        else:
            risk = RiskLevel.MEDIUM

        return {
            "risk_level": risk,
            "policy": RISK_POLICIES[risk],
            "required_clauses": REQUIRED_CLAUSE_KEYWORDS
        }
