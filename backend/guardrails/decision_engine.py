class GuardrailsDecisionEngine:
    def decide(self, evaluation, policy, risk):
        if evaluation["faithfulness"] >= policy["min_faithfulness"] and \
           evaluation["completeness"]["score"] >= policy["min_completeness"]:
            return {"status": "ALLOW", "reason": "Answer meets regulatory safety thresholds"}
        return {"status": "BLOCK", "reason": "Answer failed safety checks"}
