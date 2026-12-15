from app.agents.workflow import run_task
from app.db import api_repository as repository
from app.schemas.content import ContentRequest, ContentStatus, PresentationRequest
class CourseNotFoundError(Exception):
  "Raised when the requested course does not exist."
class ContentNotFoundError(Exception):
  "Raised when the requested content does not exist."
class ContentDeleteError(Exception):
  "Raised when content cannot be deleted (e.g., already published)."
class NoSqlTablesError(Exception):
  "Raised when SQL questions are asked for and the course has no SQL tables."

async def generate_draft(data: ContentRequest, user_id: int | None = None):
  if await repository.get_course(data.course_id) is None:
    raise CourseNotFoundError(f"Course with id {data.course_id} not found")
  payload = data.model_dump(mode="json")
  if "sql" in data.question_types:
    # SQL questions are written on the course's SQL tables
    schema = await repository.get_sql_schema(data.course_id)
    if not schema.ddl:
      raise NoSqlTablesError("This course has no SQL tables yet. Add them first.")
    payload["sql_schema_ddl"] = schema.ddl
  body = await run_task("generate_content", payload)
  return await repository.create_content(
      course_id=data.course_id,
      content_type=data.content_type.value,
      topic=data.topic,
      difficulty=data.difficulty.value,
      body=body,
      status=ContentStatus.pending_review,
      created_by=user_id,
  )

async def generate_presentation(data: PresentationRequest, user_id: int | None = None):
  if await repository.get_course(data.course_id) is None:
    raise CourseNotFoundError(f"Course with id {data.course_id} not found")
  body = await run_task("create_presentation", data.model_dump(mode="json"))
  return await repository.create_presentation(data.course_id, body, created_by=user_id)

async def get_content(content_id: int):
  content = await repository.get_content(content_id)
  if content is None:
    raise ContentNotFoundError(f"Content with id {content_id} not found")
  return content

async def list_course_content(course_id: int):
  if await repository.get_course(course_id) is None:
    raise CourseNotFoundError(f"Course with id {course_id} not found")
  return await repository.list_content_by_course(course_id) or []

async def list_for_student(user_id: int):
  """Published quizzes/exams/assignments and approved slides of the student's courses."""
  contents = await repository.list_published_for_student(user_id)
  course_ids = [c.id for c in await repository.list_courses(user_id)]
  slides = await repository.list_presentations(course_ids, status="published")
  return contents, slides

async def delete_content(content_id: int) -> bool:
  content = await repository.get_content(content_id)
  if content is None:
    raise ContentNotFoundError(f"Content with id {content_id} not found")
  if content.status == ContentStatus.published:
    raise ContentDeleteError("Published content can't be deleted")
  await repository.delete_content(content_id)
  return True
