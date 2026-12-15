from app.db import api_repository as repository
from app.schemas.course import CourseCreate, SqlDatasetCreate
class CourseNotFoundError(Exception):
  "Raised when a requested course does not exist."

async def list_courses(user_id: int | None = None):
  # only the user's courses; an empty list (not a message) when there are none
  return await repository.list_courses(user_id) or []

async def get_course(course_id: int):
  course = await repository.get_course(course_id)
  if course is None:
    raise CourseNotFoundError(f"Course with id {course_id} not found")
  return course

async def create_course(data: CourseCreate, creator_id: int | None = None):
  # the creator joins the course with their account role
  return await repository.create_course(name=data.name, code=data.code, creator_id=creator_id)

async def update_course(course_id: int, data: CourseCreate):
  existing = await repository.get_course(course_id)
  if existing is None:
    raise CourseNotFoundError(f"Course with id {course_id} not found")
  return await repository.update_course(
      course_id, name=data.name, code=data.code
  )

async def delete_course(course_id: int) -> bool:
  existing = await repository.get_course(course_id)
  if existing is None:
    raise CourseNotFoundError(f"Course with id {course_id} not found")
  await repository.delete_course(course_id)
  return True

async def get_sql_schema(course_id: int):
  await get_course(course_id)
  return await repository.get_sql_schema(course_id)

async def list_sql_datasets(course_id: int):
  await get_course(course_id)
  return await repository.list_sql_datasets(course_id)

async def add_sql_dataset(course_id: int, user_id: int, data: SqlDatasetCreate):
  await get_course(course_id)
  return await repository.add_sql_dataset(course_id, user_id, data.name, data.setup_sql)
