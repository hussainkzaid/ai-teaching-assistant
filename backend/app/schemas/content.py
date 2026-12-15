from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict


class ContentType(str, Enum):
    quiz = "quiz"
    exam = "exam"
    assignment = "assignment"


class Difficulty(str, Enum):
    easy = "easy"
    medium = "medium"
    hard = "hard"

class ContentStatus(str, Enum):
  draft = "draft"
  pending_review = "pending_review"
  published = "published"
  rejected = "rejected"
class ContentRequest(BaseModel):
    course_id: int
    content_type: ContentType
    topic: str
    difficulty: Difficulty
    # Needed by the content generator (Role 6 ContentRequest); defaults keep old requests working.
    num_questions: int = 5
    question_types: list[Literal["mcq", "true_false", "short_answer", "essay", "sql"]] = ["mcq", "short_answer"]
    points_per_question: float = 2.0
    language: Literal["auto", "en", "ar"] = "auto"
    extra_instructions: Optional[str] = None


class ContentDraft(BaseModel):
    id: int
    course_id: int
    content_type: ContentType
    topic: str
    difficulty: Difficulty
    status: ContentStatus
    body: dict  # Role 6 ContentDraft: title, questions[{id, question_text, question_type, options, ...}]
    reject_reason: Optional[str] = None
    submitted: Optional[bool] = None  # student view only: already submitted?

    model_config = ConfigDict(from_attributes=True)


class PresentationRequest(BaseModel):
    course_id: int
    topic: str
    num_slides: int = 8
    language: Literal["auto", "en", "ar"] = "auto"
    extra_instructions: Optional[str] = None


class PresentationDraft(BaseModel):
    id: int
    course_id: int
    topic: str
    status: ContentStatus
    body: dict  # Role 6 PresentationDraft: title, slides[{id, number, title, bullets, speaker_notes, sources}]
    reject_reason: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
