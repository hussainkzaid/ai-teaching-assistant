"""Course Q&A

Owner: Role 5 - RAG / LLM
Does: Answer course questions only from retrieved material, with citations.

TODO:
- answer(question, course_id) -> answer + citations
- say 'not found' when the material does not cover it
"""

"""LangChain grounded Q&A; no Streamlit dependency."""
import re
from functools import lru_cache
from typing import Callable

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq



from .prompts import QA_PROMPT
from .retrieve import retrieve
from .schemas import Citation, QAResponse, RetrievedChunk

CITE_PATTERN = re.compile(r"\[S([1-9][0-9]*)\]")
INSUFFICIENT = "I could not find sufficient information in the approved course materials."

class LLMProviderError(RuntimeError):
    pass

@lru_cache(maxsize=1)
def _llm() -> BaseChatModel:
    # No default model identifier is invented. Set GROQ_MODEL in .env.
    import os
    from dotenv import load_dotenv
    from .ingest import ROOT_DIR
    load_dotenv(ROOT_DIR / ".env")
    model = os.getenv("GROQ_MODEL")
    if not model:
        raise LLMProviderError("GROQ_MODEL must be configured")
    if not os.getenv("GROQ_API_KEY"):
        raise LLMProviderError("GROQ_API_KEY must be configured")
    return ChatGroq(model=model, temperature=0)

def _insufficient(course_id: str, count: int) -> QAResponse:
    return QAResponse(answer=INSUFFICIENT, citations=[], status="insufficient_evidence",
                      course_id=course_id, retrieved_chunks_count=count)

def answer_question(question: str, course_id: str, k: int = 5,
                    *, llm: BaseChatModel | None = None,
                    retriever: Callable[..., list[RetrievedChunk]] = retrieve) -> QAResponse:
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must be a nonempty string")
    if not isinstance(course_id, str) or not course_id.strip() or course_id != course_id.strip():
        raise ValueError("course_id must be a canonical nonempty string")
    chunks = retriever(question, course_id, k=k)
    if not chunks:
        return _insufficient(course_id, 0)
    # A deliberately simple MVP evidence gate: model must explicitly abstain
    # when context is irrelevant. This is NOT an independently verified judge.
    sources = {f"S{i}": c for i, c in enumerate(chunks, start=1)}
    context = "\n\n".join(
        f"[S{i}]\n{c.content}" for i, c in enumerate(chunks, start=1)
    )
    try:
        chain = QA_PROMPT | (llm if llm is not None else _llm())
        response = chain.invoke({"question": question.strip(), "context": context})
        text = response.content
        if not isinstance(text, str):
            raise ValueError("Unexpected LLM response type")
    except Exception as exc:
        raise LLMProviderError("LLM generation failed") from exc
    text = text.strip()
    if not text or "INSUFFICIENT_EVIDENCE" in text:
        return _insufficient(course_id, len(chunks))
    mentioned = list(dict.fromkeys(CITE_PATTERN.findall(text)))
    # Reject fabricated citation identifiers rather than silently accepting.
    if not mentioned or any(f"S{n}" not in sources for n in mentioned):
        return _insufficient(course_id, len(chunks))
    citations = [Citation(id=f"S{n}", source=sources[f"S{n}"].source,
                          page=sources[f"S{n}"].page,
                          course_id=sources[f"S{n}"].course_id)
                 for n in mentioned]
    return QAResponse(answer=text, citations=citations, status="answered",
                      course_id=course_id, retrieved_chunks_count=len(chunks))
        