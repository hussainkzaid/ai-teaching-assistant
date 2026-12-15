from typing import Literal
from pydantic import BaseModel, Field

class RetrievedChunk(BaseModel):
    content: str
    course_id: str
    source: str
    page: int
    distance: float | None = None
    # Existing ingest.py does not store document_id or chunk_id.

class Citation(BaseModel):
    id: str
    source: str
    page: int
    course_id: str

class QAResponse(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    status: Literal["answered", "insufficient_evidence"]
    course_id: str
    retrieved_chunks_count: int
