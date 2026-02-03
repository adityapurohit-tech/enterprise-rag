from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

from backend.services.rag_service import RAGService
from backend.config.runtime import RAG_MODE

app = FastAPI(
    title="Regulatory-Grade Risk-Aware RAG API",
    description="Enterprise RAG system with risk-aware guardrails, hallucination control, and audit readiness",
    version="1.1.0"
)

rag = RAGService()

# Request / Response Models
class QueryRequest(BaseModel):
    query: str


class QueryResponse(BaseModel):
    query: str
    mode: str
    decision: Dict[str, Any]
    answer: Optional[str]
    citations: List[str]
    risk_level: Optional[str]
    root_cause: Optional[List[str]]
    evaluation: Optional[Dict[str, Any]]

# Health Check
@app.get("/")
def health_check():
    return {
        "status": "ok",
        "service": "enterprise-rag",
        "mode": RAG_MODE
    }



# Main Query
@app.post("/api/v1/query", response_model=QueryResponse)
def run_query(payload: QueryRequest):
    result = rag.answer(payload.query)

    return {
        "query": result["query"],
        "mode": RAG_MODE,
        "decision": result["decision"],
        "answer": result.get("answer"),
        "citations": result.get("citations", []),
        "risk_level": (
            result["risk_level"].value
            if result.get("risk_level")
            else None
        ),
        "root_cause": result.get("root_cause"),
        "evaluation": result.get("evaluation"),
    }
