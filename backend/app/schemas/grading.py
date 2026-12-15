from pydantic import BaseModel, ConfigDict


class GradeApprove(BaseModel):
    final_score: float
    feedback: str | None = None


class Grade(BaseModel):
    submission_id: int
    status: str                       # proposed | approved
    proposed_score: float | None = None
    proposed_feedback: str | None = None
    final_score: float | None = None
    feedback: str | None = None

    model_config = ConfigDict(from_attributes=True)


class GradeResult(BaseModel):         # اللي الطالب يشوفه
    final_score: float
    feedback: str | None = None

    model_config = ConfigDict(from_attributes=True)

class QuestionGrade(BaseModel):     # grade one question by hand
    score: float
    feedback: str | None = None


class AcceptSuggestion(BaseModel):  # accept the AI suggestion (one question, or all when empty)
    question_id: str | None = None
