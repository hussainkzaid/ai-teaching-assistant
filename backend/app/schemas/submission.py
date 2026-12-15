from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict


class ContentStatus(str, Enum):
  DRAFT = "draft"
  PUBLISHED = "published"
class Answer(BaseModel):
    question_id: int | str  # generated questions have string ids (e.g. "q_1a2b")
    answer: str
class SubmissionCreate(BaseModel):
    content_id: int
    answers: list[Answer]

class Submission(BaseModel):
    id: int
    content_id: int
    answers: list[Answer]
    # filled from the database
    student: str | None = None
    student_name: str | None = None
    status: str | None = None          # submitted | graded | released
    results: dict = {}                 # {question_id: {status: graded|ai_graded|pending, score, max, feedback}}
    total: float = 0
    max_total: float = 0
    submitted_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
