from enum import Enum


class RiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# Stricter domains demand a higher share of verified claims.
# faithfulness = fraction of answer claims supported by retrieved evidence.
RISK_POLICIES = {
    RiskLevel.LOW: {"min_faithfulness": 0.5, "min_completeness": 0.5},
    RiskLevel.MEDIUM: {"min_faithfulness": 0.67, "min_completeness": 0.6},
    RiskLevel.HIGH: {"min_faithfulness": 0.8, "min_completeness": 0.8},
    RiskLevel.CRITICAL: {"min_faithfulness": 1.0, "min_completeness": 1.0},
}

HIGH_RISK_TERMS = ["covered", "coverage", "exclusion", "medication", "readmission"]


class RagDecisionContext:
    def build(self, query: str, domain: str) -> dict:
        q = query.lower()
        if domain == "clinical_advice":
            risk = RiskLevel.CRITICAL
        elif domain == "clinical" or any(t in q for t in HIGH_RISK_TERMS):
            risk = RiskLevel.HIGH
        else:
            risk = RiskLevel.MEDIUM

        return {"risk_level": risk, "policy": RISK_POLICIES[risk]}
