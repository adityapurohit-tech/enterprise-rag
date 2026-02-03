def compute_faithfulness(context, answer):
    if not answer:
        return 0.0
    overlap = sum(1 for w in answer.split() if w in context)
    return min(1.0, overlap / max(1, len(answer.split())))
