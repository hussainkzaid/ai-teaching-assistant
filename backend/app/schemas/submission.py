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

    model_config = ConfigDict(from_attributes=True)
    