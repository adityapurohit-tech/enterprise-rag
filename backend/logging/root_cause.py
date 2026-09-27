def analyze_root_cause(evaluation: dict, policy: dict) -> list[str]:
    causes = []
    if evaluation["grounding"]["unsupported_numbers"]:
        causes.append("UNSUPPORTED_NUMBER")
    if evaluation["faithfulness"] < policy["min_faithfulness"]:
        causes.append("LOW_FAITHFULNESS")
    if evaluation["completeness"]["score"] < policy["min_completeness"]:
        causes.append("INCOMPLETE_ANSWER")
    if not causes:
        causes.append("PASSED_ALL_CHECKS")
    return causes
