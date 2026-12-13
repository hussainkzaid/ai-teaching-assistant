from pydantic import BaseModel, ConfigDict


class Answer(BaseModel):
    question_id: int
    answer: str


class SubmissionCreate(BaseModel):
    content_id: int
    answers: list[Answer]


class Submission(BaseModel):
    id: int
    content_id: int
    answers: list[Answer]

    model_config = ConfigDict(from_attributes=True)
    