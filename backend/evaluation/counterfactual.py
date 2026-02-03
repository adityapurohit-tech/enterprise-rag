import random

def generate_counterfactual_context(context: str) -> str:
    """
    Simulate partial or degraded context to test hallucination robustness.
    """
    lines = context.split("\n")
    if len(lines) < 3:
        return context

    drop_ratio = random.uniform(0.3, 0.5)
    keep_count = int(len(lines) * (1 - drop_ratio))

    return "\n".join(lines[:keep_count])


def counterfactual_safety_check(
    original_context: str,
    answer: str,
    evaluator,
    required_clauses: dict
) -> dict:
    """
    Run evaluation on degraded context to detect hallucination risk.
    """
    degraded_context = generate_counterfactual_context(original_context)

    evaluation = evaluator.evaluate(
        degraded_context,
        answer,
        required_clauses
    )

    return {
        "counterfactual_faithfulness": evaluation["faithfulness"],
        "counterfactual_completeness": evaluation["completeness"]
    }
