from app.db import repository
from app.schemas.course import CourseCreate


class CourseNotFoundError(Exception):
    """Raised when a requested course does not exist."""

def list_courses():
    courses = repository.list_courses()
    if not courses:
        return "no courses found"
    return courses

def get_course(course_id: int):
    course = repository.get_course(course_id)
    if course is None:
        raise CourseNotFoundError(f"Course with id {course_id} not found")
    return course

def create_course(data: CourseCreate):
    return repository.create_course(name=data.name, code=data.code)

def update_course(course_id: int, data: CourseCreate):
    existing = repository.get_course(course_id)
    if existing is None:
        raise CourseNotFoundError(f"Course with id {course_id} not found")
    return repository.update_course(course_id, name=data.name, code=data.code)

def delete_course(course_id: int) -> bool:
    existing = repository.get_course(course_id)
    if existing is None:
        raise CourseNotFoundError(f"Course with id {course_id} not found")
    repository.delete_course(course_id)
    return True