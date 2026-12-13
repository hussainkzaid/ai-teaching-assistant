from fastapi import APIRouter, HTTPException, status

from app.schemas.content import ContentRequest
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


@router.post("/generate", status_code=status.HTTP_201_CREATED)
async def generate_draft_route(data: ContentRequest):
  try:
    return await generate_draft(data)
  except CourseNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/{content_id}")
async def get_content_route(content_id: int):
  try:
    return get_content(content_id)
  except ContentNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/course/{course_id}")
async def list_course_content_route(course_id: int):
  try:
    return list_course_content(course_id)
  except CourseNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.delete("/{content_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_content_route(content_id: int):
  try:
    delete_content(content_id)
  except ContentNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
  except ContentDeleteError as exc:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))