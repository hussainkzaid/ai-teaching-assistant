from app.agents.workflow import run_task
from app.db import repository
from app.schemas.content import ContentRequest,ContentStatus
class CourseNotFoundError(Exception):
  "Raised when the requested course does not exist."
class ContentNotFoundError(Exception):
  "Raised when the requested content does not exist."
class ContentDeleteError(Exception):
  "Raised when content cannot be deleted (e.g., already published)."

async def generate_draft(data: ContentRequest):
  if await repository.get_course(data.course_id) is None:
    raise CourseNotFoundError(f"Course with id {data.course_id} not found")
  body = await run_task("generate_content", data.model_dump(mode="json"))
  return await repository.create_content(
      course_id=data.course_id,
      content_type=data.content_type.value,
      topic=data.topic,
      difficulty=data.difficulty.value,
      body=body,
      status=ContentStatus.pending_review,
  )

async def get_content(content_id: int):
  content = await repository.get_content(content_id)
  if content is None:
    raise ContentNotFoundError(f"Content with id {content_id} not found")
  return content

async def list_course_content(course_id: int):
  if await repository.get_course(course_id) is None:
    raise CourseNotFoundError(f"Course with id {course_id} not found")
  return await repository.list_content_by_course(course_id) or []

async def delete_content(content_id: int) -> bool:
  content = await repository.get_content(content_id)
  if content is None:
    raise ContentNotFoundError(f"Content with id {content_id} not found")
  if content.status == ContentStatus.published:
    raise ContentDeleteError("Published content can't be deleted")
  await repository.delete_content(content_id)
  return True
