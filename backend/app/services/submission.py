from app.db import api_repository as repository
from app.schemas.content import ContentStatus
from app.schemas.submission import SubmissionCreate

async def create_submission(data: SubmissionCreate, student_id: int):
  content = await repository.get_content(data.content_id)
  if content is None:
    return None
  if content.status != ContentStatus.published:
    raise ValueError("Content is not published yet")
  # mcq / true_false are graded here; the rest waits for propose_grade
  return await repository.create_submission(
      content_id=data.content_id,
      answers=[a.model_dump() for a in data.answers],
      student_id=student_id,
  )

async def get_submission(submission_id: int, for_student: bool = False):
  return await repository.get_submission(submission_id, for_student=for_student)

async def list_content_submissions(content_id: int):
  return await repository.list_submissions_by_content(content_id)

async def list_submissions(course_ids: list[int], content_id: int | None = None, only_pending: bool = False):
  subs = (await repository.list_submissions_by_content(content_id) if content_id
          else await repository.list_submissions(course_ids))
  if only_pending:
    subs = [s for s in subs if any(r["status"] != "graded" for r in s.results.values())]
  return subs

async def my_submissions(student_id: int):
  return await repository.list_my_submissions(student_id)
