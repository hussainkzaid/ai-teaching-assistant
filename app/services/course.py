from app.db import repository
from app.schemas.course import CourseCreate
class CourseNotFoundError(Exception):
  "Raised when a requested course does not exist."

async def list_courses():
  courses = await repository.list_courses()
  if not courses:
    return "no courses found"
  return courses

async def get_course(course_id: int):
  course = await repository.get_course(course_id)
  if course is None:
    raise CourseNotFoundError(f"Course with id {course_id} not found")
  return course

async def create_course(data: CourseCreate):
  return await repository.create_course(name=data.name, code=data.code)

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
