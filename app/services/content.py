# from app.agents.workflow import run_task
# from app.db import repository
from app.schemas.content import ContentRequest


class CourseNotFoundError(Exception):
    """Raised when the requested course does not exist."""
class ContentNotFoundError(Exception):
    """Raised when the requested content does not exist."""
class ContentDeleteError(Exception):
    """Raised when content cannot be deleted (e.g., already published)."""

async def generate_draft(data: ContentRequest):
    if repository.get_course(data.course_id) is None:
        raise CourseNotFoundError(f"Course with id {data.course_id} not found")
    body = await run_task("generate_content", data.model_dump(mode="json"))
    return repository.create_content(
        course_id=data.course_id,
        content_type=data.content_type.value,
        topic=data.topic,
        difficulty=data.difficulty.value,
        body=body,
        status="pending_review",
    )

def get_content(content_id: int):
    content = repository.get_content(content_id)
    if content is None:
        raise ContentNotFoundError(f"Content with id {content_id} not found")
    return content

def list_course_content(course_id: int):
    if repository.get_course(course_id) is None:
        raise CourseNotFoundError(f"Course with id {course_id} not found")
    return repository.list_content_by_course(course_id) or []

def delete_content(content_id: int) -> bool:
    content = repository.get_content(content_id)
    if content is None:
        raise ContentNotFoundError(f"Content with id {content_id} not found")
    if content.status == "published":
        raise ContentDeleteError("Published content can't be deleted")
    repository.delete_content(content_id)
    return True