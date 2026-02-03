# Regulatory-Grade Risk-Aware Enterprise RAG

An enterprise-grade **Retrieval-Augmented Generation (RAG)** system designed for **regulated domains** (insurance, legal, healthcare) with **risk-aware guardrails**, **hallucination prevention**, and **deterministic safety fallbacks**.

This project goes beyond standard RAG by enforcing **policy-driven decisioning**, **explainability**, and **fail-safe behavior** when answers are incomplete or unsafe.

---

## 🔍 Why This Project Is Different

Most RAG systems:
- Always answer (even when wrong)
- Hallucinate confidently
- Lack explainability
- Are unsafe for regulated domains

This system:
- **Blocks unsafe answers**
- **Explains why an answer was blocked**
- **Falls back to deterministic extraction in demo mode**
- **Performs counterfactual safety checks**
- **Enforces domain-aware policies**

---

## 🧠 Core Capabilities

### 1. Risk-Aware Query Classification
- Automatically classifies queries by **risk level** (LOW / MEDIUM / HIGH / CRITICAL)
- Detects **domain** (policy vs medical)
- Enforces **hard safety blocks** for medical queries

---

### 2. Hybrid Retrieval
- Dense vector search (embeddings)
- Sparse keyword search (BM25)
- Domain-aware retrieval routing

---

### 3. Hallucination Detection
Each generated answer is evaluated on:
- **Faithfulness** (grounded in source context)
- **Completeness** (mandatory clauses present)

Answers failing thresholds are **blocked**.

---

### 4. Deterministic Fallback (Demo Mode)
When LLM output fails safety checks:
- System extracts clauses directly from documents
- No generation
- No hallucination
- Fully auditable

Used **only in demo mode**.

---

### 5. Explainability & Root Cause Analysis
Every response includes:
- Decision (`ALLOW` / `BLOCK`)
- Root cause (`INCOMPLETE_ANSWER`, `LOW_FAITHFULNESS`, etc.)
- Missing clauses
- Citations to source documents

---

### 6. Counterfactual Safety Check
The system evaluates:
> “Would this answer still be safe if context were slightly different?”

This prevents brittle or misleading outputs.

---

### 7. Self-Critique
The system generates a **self-explanation** describing:
- Why an answer was allowed or blocked
- What safety mechanisms were applied

---

## 🏗️ Architecture Overview
Query
↓
Risk & Domain Classification
↓
Hybrid Retrieval (Vector + BM25)
↓
Context Compression
↓
LLM Generation
↓
Safety Evaluation
↓
Guardrails Decision
├─ ALLOW → Return answer
└─ BLOCK → Explain why / fallback (demo mode)

---

## 🚀 API (FastAPI)

### Health Check
```http
GET /

POST /query

{
  "query": "What is the policy start date?"
}


{
  "query": "What is the policy start date?",
  "decision": {
    "status": "ALLOW",
    "reason": "Deterministic extraction (demo mode)"
  },
  "answer": "01 January 2024",
  "citations": ["allow_policy.txt#page1"],
  "risk_level": "medium",
  "root_cause": ["INCOMPLETE_ANSWER"]
}

## Running Locally
python -m scripts.ingest_docs
python -m scripts.test_rag

To start the API:
uvicorn backend.api.main:app --reload