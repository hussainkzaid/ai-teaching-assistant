from fastapi import APIRouter, Depends, HTTPException, status
from app.agents.workflow import WorkflowError
from app.core.deps import get_current_user, require_course_member, require_role
from app.core.roles import Role
from app.schemas.content import ContentDraft, ContentRequest, PresentationDraft, PresentationRequest
from app.services.content import (
    ContentDeleteError,
    ContentNotFoundError,
    CourseNotFoundError,
    NoSqlTablesError,
    delete_content,
    generate_draft,
    generate_presentation,
    get_content,
    list_course_content,
    list_for_student,
)

router = APIRouter(prefix="/content", tags=["content"])

def _generation_failed(exc: WorkflowError) -> HTTPException:
  if "NoContextError" in str(exc) or "no course material" in str(exc):
    # not a server failure: the course has no indexed files yet (or none ready)
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                         detail="No course material found. Upload the course files first and wait until they are ready.")
  return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Generation failed, try again. ({exc})")

@router.post(
    "/generate",
    response_model=ContentDraft,
    status_code=status.HTTP_201_CREATED,
)
async def generate_draft_route(data: ContentRequest, user=Depends(require_role(Role.doctor, Role.ta))):
  await require_course_member(data.course_id, user, staff=True)
  try:
    return await generate_draft(data, user.id)
  except CourseNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
  except NoSqlTablesError as exc:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
  except WorkflowError as exc:
    raise _generation_failed(exc)

@router.post(
    "/presentation",
    response_model=PresentationDraft,
    status_code=status.HTTP_201_CREATED,
)
async def generate_presentation_route(data: PresentationRequest, user=Depends(require_role(Role.doctor, Role.ta))):
  await require_course_member(data.course_id, user, staff=True)
  try:
    return await generate_presentation(data, user.id)
  except CourseNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
  except WorkflowError as exc:
    raise _generation_failed(exc)

@router.get("/published")
async def list_published_route(user=Depends(require_role(Role.student))):
  """Student: published content (model answers hidden) and approved slides of my courses."""
  contents, slides = await list_for_student(user.id)
  return {
      "content": [ContentDraft.model_validate(c) for c in contents],
      "presentations": [PresentationDraft.model_validate(p) for p in slides],
  }

@router.get(
    "/{content_id}",
    response_model=ContentDraft,
)
async def get_content_route(content_id: int, user=Depends(require_role(Role.doctor, Role.ta))):
  # staff only: the full body has the model answers
  try:
    content = await get_content(content_id)
  except ContentNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
  await require_course_member(content.course_id, user, staff=True)
  return content

@router.get(
    "/course/{course_id}",
    response_model=list[ContentDraft],
)
async def list_course_content_route(course_id: int, user=Depends(require_role(Role.doctor, Role.ta))):
  await require_course_member(course_id, user, staff=True)
  try:
    return await list_course_content(course_id)
  except CourseNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

@router.delete(
    "/{content_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_content_route(content_id: int, user=Depends(require_role(Role.doctor, Role.ta))):
  try:
    content = await get_content(content_id)
    await require_course_member(content.course_id, user, staff=True)
    await delete_content(content_id)
  except ContentNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
  except ContentDeleteError as exc:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
