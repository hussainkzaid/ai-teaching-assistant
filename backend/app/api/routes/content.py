from fastapi import APIRouter, Depends, HTTPException, status
from app.core.deps import get_current_user, require_role
from app.core.roles import Role
from app.schemas.content import ContentDraft, ContentRequest
from app.services.content import (
    ContentDeleteError,
    ContentNotFoundError,
    CourseNotFoundError,
    delete_content,
    generate_draft,
    get_content,
    list_course_content,
)

router = APIRouter(prefix="/content", tags=["content"])

@router.post(
    "/generate",
    response_model=ContentDraft,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def generate_draft_route(data: ContentRequest):
  try:
    return await generate_draft(data)
  except CourseNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

@router.get(
    "/{content_id}",
    response_model=ContentDraft,
    dependencies=[Depends(get_current_user)],
)
async def get_content_route(content_id: int):
  try:
    return await get_content(content_id)
  except ContentNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

@router.get(
    "/course/{course_id}",
    response_model=list[ContentDraft],
    dependencies=[Depends(get_current_user)],
)
async def list_course_content_route(course_id: int):
  try:
    return await list_course_content(course_id)
  except CourseNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
  
@router.delete(
    "/{content_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def delete_content_route(content_id: int):
  try:
    await delete_content(content_id)
  except ContentNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
  except ContentDeleteError as exc:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
