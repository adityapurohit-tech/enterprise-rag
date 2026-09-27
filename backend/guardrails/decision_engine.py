class GuardrailsDecisionEngine:
    def decide(self, evaluation: dict, policy: dict) -> dict:
        grounding = evaluation["grounding"]

        # Hard rule, independent of risk tier: a number that isn't in the sources
        # (date, amount, duration, dose) is never shown to a user.
        if grounding["unsupported_numbers"]:
            return {
                "status": "BLOCK",
                "reason": f'Answer contains numbers not found in sources: {", ".join(grounding["unsupported_numbers"])}',
            }

        if evaluation["faithfulness"] < policy["min_faithfulness"]:
            return {
                "status": "BLOCK",
                "reason": f'Only {evaluation["faithfulness"]:.0%} of claims are supported by sources '
                          f'(policy requires {policy["min_faithfulness"]:.0%})',
            }

        if evaluation["completeness"]["score"] < policy["min_completeness"]:
            return {
                "status": "BLOCK",
                "reason": "Answer omits mandatory clauses: " + ", ".join(evaluation["completeness"]["missing_clauses"]),
            }

        return {"status": "ALLOW", "reason": "Answer meets grounding and completeness thresholds for this risk tier"}
