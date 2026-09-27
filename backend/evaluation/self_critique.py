EXPLANATIONS = {
    "PROMPT_INJECTION": "The query matched a prompt-injection pattern, so it was refused before "
                        "retrieval or generation ran.",
    "CLINICAL_ADVICE_BLOCK": "The query asks for an individual clinical decision (dosing, diagnosis or treatment). "
                             "The system answers what documents say, but never makes patient-specific decisions; "
                             "those require a licensed clinician.",
    "LOW_RETRIEVAL_CONFIDENCE": "No document passage was relevant enough to this question, so the system returned "
                                "'not found' without calling the language model, rather than risk a guess.",
    "MODEL_ABSTAINED": "The language model reported that the retrieved sources do not contain the answer.",
    "UNSUPPORTED_NUMBER": "The generated answer contained a number that does not appear in any source. "
                          "Fabricated numbers are always blocked.",
    "LOW_FAITHFULNESS": "Too few of the generated answer's claims could be matched to evidence in the sources.",
    "INCOMPLETE_ANSWER": "The generated answer left out mandatory clauses (e.g. exclusions) present in the sources, "
                         "which could mislead.",
    "EXTRACTIVE_FALLBACK": "The generated answer failed verification, so the system returned verbatim source "
                           "sentences instead. No generated text is shown.",
    "PASSED_ALL_CHECKS": "Every claim in the answer was matched to source evidence and met the thresholds "
                         "for this risk tier.",
}


def generate_self_critique(root_causes: list[str]) -> str:
    """Deterministic, audit-safe explanation of why the system responded as it did."""
    return " ".join(EXPLANATIONS[c] for c in root_causes if c in EXPLANATIONS)
