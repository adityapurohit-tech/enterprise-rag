from backend.evaluation.faithfulness import compute_faithfulness
from backend.evaluation.completeness import compute_completeness_score

class AnswerEvaluator:
    def evaluate(
        self,
        context: str,
        answer: str,
        required_clauses: set
    ) -> dict:
        """
        Evaluate answer faithfulness and completeness
        """

        return {
            "faithfulness": compute_faithfulness(context, answer),
            "completeness": compute_completeness_score(
                context,
                answer,
                required_clauses
            )
        }
