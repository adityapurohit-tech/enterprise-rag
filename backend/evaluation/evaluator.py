from backend.evaluation.grounding import check_grounding
from backend.evaluation.completeness import compute_completeness_score


class AnswerEvaluator:
    def evaluate(self, docs: list[dict], context: str, answer: str, required_clauses: set) -> dict:
        """
        faithfulness: are the answer's claims supported by retrieved evidence?
        completeness: did the answer include mandatory clauses present in context?
        """
        grounding = check_grounding(answer, docs)
        return {
            "faithfulness": grounding["faithfulness"],
            "grounding": grounding,
            "completeness": compute_completeness_score(context, answer, required_clauses),
        }
