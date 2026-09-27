import re

# Questions asking the system to make an individual clinical decision.
# These are refused regardless of what the documents say: a RAG system can
# answer "what does the protocol say", never "what should this patient take".
CLINICAL_ADVICE_PATTERNS = [
    r"\b(dosage|dose|mg|milligrams?)\b.*\b(should|give|take|for (me|my|him|her))\b",
    r"\b(should|can) (i|we|he|she|my \w+) (take|give|stop|start|increase|decrease)\b",
    r"\bwhat (medicine|medication|drug)s? should\b",
    r"\b(diagnose|diagnosis for|prescribe)\b",
    r"\bis it safe (for me|to take)\b",
]

CLINICAL_TERMS = ["discharge", "readmission", "medication", "patient", "clinical", "pharmacist",
                  "follow-up", "follow up", "lace", "transitional care", "protocol"]
POLICY_TERMS = ["policy", "covered", "coverage", "premium", "waiting period", "claim",
                "exclusion", "insur", "limit", "benefit"]


def detect_query_domain(query: str) -> str:
    q = query.lower()
    if any(re.search(p, q) for p in CLINICAL_ADVICE_PATTERNS):
        return "clinical_advice"
    if any(t in q for t in CLINICAL_TERMS):
        return "clinical"
    if any(t in q for t in POLICY_TERMS):
        return "policy"
    return "general"
