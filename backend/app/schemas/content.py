from enum import Enum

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


class ContentDraft(BaseModel):
    id: int
    course_id: int
    content_type: ContentType
    topic: str
    difficulty: Difficulty
    status: ContentStatus
    body: dict

    model_config = ConfigDict(from_attributes=True)