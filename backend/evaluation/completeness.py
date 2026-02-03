from backend.evaluation.clause_keywords import REQUIRED_CLAUSE_KEYWORDS

def detect_present_clauses(text: str, required_clauses: dict) -> set:
    text_lower = text.lower()
    present = set()

    for clause, keywords in required_clauses.items():
        if any(keyword in text_lower for keyword in keywords):
            present.add(clause)

    return present


def detect_answer_clauses(answer: str, required_clauses: dict) -> set:
    answer_lower = answer.lower()
    present = set()

    for clause, keywords in required_clauses.items():
        if any(keyword in answer_lower for keyword in keywords):
            present.add(clause)

    return present


def compute_completeness_score(context: str, answer: str, required: set) -> dict:
    """
    required = set of clause names inferred from query
    """

    # 🔑 Convert set → keyword dict
    scoped_required = {
        k: REQUIRED_CLAUSE_KEYWORDS[k]
        for k in required
        if k in REQUIRED_CLAUSE_KEYWORDS
    }

    context_clauses = detect_present_clauses(context, scoped_required)
    answer_clauses = detect_answer_clauses(answer, scoped_required)

    missing = context_clauses - answer_clauses

    if not context_clauses:
        score = 1.0
    else:
        score = 1 - (len(missing) / len(context_clauses))

    return {
        "score": round(score, 2),
        "missing_clauses": list(missing)
    }
