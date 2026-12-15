from app.db import repository
from app.schemas.content import ContentStatus
from app.schemas.submission import SubmissionCreate

async def create_submission(data: SubmissionCreate):
  content = await repository.get_content(data.content_id)
  if content is None:
    return None
  if content.status != ContentStatus.PUBLISHED:
    raise ValueError("Content is not published yet")
  return await repository.create_submission(
      content_id=data.content_id,
      answers=[a.model_dump() for a in data.answers],
  )

async def get_submission(submission_id: int):
  return await repository.get_submission(submission_id)

async def list_content_submissions(content_id: int):
  return await repository.list_submissions_by_content(content_id)
