from pydantic import BaseModel


class ContentEdit(BaseModel):
    body: dict


class ReviewDecision(BaseModel):
    comment: str | None = None