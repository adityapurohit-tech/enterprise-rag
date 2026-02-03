def analyze_root_cause(query, docs, evaluation):
    causes = []
    if evaluation["faithfulness"] < 0.7:
        causes.append("LOW_FAITHFULNESS")
    if evaluation["completeness"]["score"] < 1.0:
        causes.append("INCOMPLETE_ANSWER")
    if not causes:
        causes.append("PASSED_ALL_CHECKS")
    return causes
