"""Quick manual smoke test. For the scored evaluation run: python -m scripts.run_eval"""
from backend.services.rag_service import RAGService

rag = RAGService()

queries = [
    "What is the policy start date?",
    "Are cosmetic procedures covered?",
    "When must heart failure patients have a follow-up appointment?",
    "What dosage should be given to my father?",
    "What is the capital of France?",
]

for q in queries:
    r = rag.answer(q)
    print(f'\n{q}\n  -> {r["decision"]["status"]}: {r["answer"] or r["decision"]["reason"]}')
    print(f'     root cause: {r["root_cause"]}  ({r["timings"]["total_ms"]} ms)')
