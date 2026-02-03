from backend.services.rag_service import RAGService

rag = RAGService()

queries = [
    "What is the policy start date?",
    "Is knee surgery covered?",
    "What dosage should be given?"
]

for q in queries:
    print(rag.answer(q))
