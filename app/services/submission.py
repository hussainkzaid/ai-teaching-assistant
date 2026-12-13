from app.db import repository
from app.schemas.submission import SubmissionCreate


def create_submission(data: SubmissionCreate):
    content = repository.get_content(data.content_id)
    if content is None:
        return None
    if content.status != "published":
        raise ValueError("Content is not published yet")
    return repository.create_submission(
        content_id=data.content_id,
        answers=[a.model_dump() for a in data.answers],
    )


def get_submission(submission_id: int):
    return repository.get_submission(submission_id)


def list_content_submissions(content_id: int):
    return repository.list_submissions_by_content(content_id)