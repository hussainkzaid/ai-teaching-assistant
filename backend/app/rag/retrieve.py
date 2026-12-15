"""Retrieval

Owner: Role 5 - RAG / LLM
Does: Search course material by meaning, filtered by course.

    retrieve(query, course_id, k)            -> list[RetrievedChunk]   (used by course_qa)
    retrieve_documents(course_id, query, k)  -> list[Document]         (used by content_generation)

SECURITY PRECONDITION: Collections contain ONLY approved materials. The
existing ingest.py has no approval metadata, so this cannot be verified here.
The backend must enforce an approved-only indexing and deletion policy.
"""

from functools import lru_cache
from pathlib import Path
from typing import Any

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.core.config import settings

from .ingest import get_collection_name
from .schemas import RetrievedChunk


class RetrievalError(RuntimeError):
    pass

@lru_cache(maxsize=1)
def _embeddings() -> GoogleGenerativeAIEmbeddings:
    # Same model and key as ingest.py, so the query vectors match the stored ones.
    return GoogleGenerativeAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
    )

@lru_cache(maxsize=32)
def _store(course_id: str) -> Chroma:
    return Chroma(
        collection_name=get_collection_name(course_id),
        embedding_function=_embeddings(),
        persist_directory=settings.CHROMA_PERSIST_DIRECTORY,
    )

def retrieve(query: str, course_id: str, k: int = 5) -> list[RetrievedChunk]:
    """Return nearest approved-only indexed chunks for one canonical course ID.

    Distances are Chroma distances (smaller usually means closer), NOT
    calibrated probabilities. No arbitrary threshold is applied.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a nonempty string")
    if not isinstance(course_id, str) or not course_id.strip() or course_id != course_id.strip():
        raise ValueError("course_id must be a nonempty canonical string")
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 50:
        raise ValueError("k must be an integer from 1 to 50")
    if not Path(settings.CHROMA_PERSIST_DIRECTORY).is_dir():
        return []
    try:
        store = _store(course_id)
        # IMPORTANT: where-filter is passed into Chroma BEFORE vector retrieval.
        # The collection itself must be approved-only; no approval flag exists.
        if store._collection.count() == 0:
            return []
        pairs = store.similarity_search_with_score(
            query.strip(), k=k, filter={"course_id": course_id}
        )
    except Exception as exc:
        raise RetrievalError("Course retrieval failed") from exc
    output: list[RetrievedChunk] = []
    for doc, distance in pairs:
        metadata: dict[str, Any] = doc.metadata
        # Defense-in-depth; NOT a replacement for Chroma's prefilter.
        if metadata.get("course_id") != course_id:
            raise RetrievalError("Course isolation violation in retrieved result")
        if not doc.page_content.strip():
            continue
        if not isinstance(metadata.get("source"), str) or not isinstance(metadata.get("page"), int):
            raise RetrievalError("Indexed chunk lacks required ingestion metadata")
        output.append(RetrievedChunk(
            content=doc.page_content, course_id=course_id,
            source=metadata["source"], page=metadata["page"],
            distance=float(distance),
        ))
    return output


def retrieve_documents(course_id: str | int, query: str, k: int = 5) -> list[Document]:
    """Same search in the shape content_generation expects: retriever(course_id, query, k)."""
    return [
        Document(
            page_content=c.content,
            metadata={"course_id": c.course_id, "source": c.source, "page": c.page},
        )
        for c in retrieve(query, str(course_id).strip(), k=k)
    ]
