# Architecture Overview

هذا الملف هيتم تحديثه بالتفاصيل الكاملة للـ Architecture.

راجع ملف `Architecture-Explained.pdf` للتفاصيل الكاملة.

## High Level Components

1. **Users** → Streamlit UI
2. **Streamlit UI** → FastAPI
3. **FastAPI** → Supervisor (LangGraph) + File Storage
4. **Supervisor** → Agents + Guardrails + Human Review Queue
5. **Agents** → RAG Pipeline + LLM Providers + App DB
6. **RAG** → Chroma Vector DB
7. **Ingestion** → File Storage → Chroma
8. **Export Service** → generates DOCX/PDF

## Priority Build Order

1. File Upload + Ingestion + Chroma
2. RAG + Course Chat Agent
3. Supervisor (LangGraph) + FastAPI + basic UI
4. Exam Generator + Review Queue
5. Exam Grader
6. Topic Preparation + Export
7. Guardrails + Observability
