from fastapi import APIRouter, Depends, HTTPException
from app.core.deps import get_current_user, require_course_member, require_role, staff_course_ids
from app.core.roles import Role
from app.db import api_repository as repository
from app.schemas.content import ContentDraft, ContentStatus, PresentationDraft
from app.schemas.review import ContentEdit, ReviewDecision
from app.services import review_service

router = APIRouter(prefix="/reviews", tags=["reviews"])
staff = require_role(Role.doctor, Role.ta)

def _handle(result):
  if result is None:
    raise HTTPException(status_code=404, detail="Content not found")
  return result

async def _check_content(content_id: int, user):
  content = await repository.get_content(content_id)
  if content is not None:
    await require_course_member(content.course_id, user, staff=True)

async def _check_slides(presentation_id: int, user):
  p = await repository.get_presentation(presentation_id)
  if p is not None:
    await require_course_member(p.course_id, user, staff=True)

@router.get("/pending", response_model=list[ContentDraft])
async def list_pending(user=Depends(staff)):
  return await review_service.list_pending(await staff_course_ids(user))

@router.get("/", response_model=list[ContentDraft])
async def list_content(status: ContentStatus | None = None, user=Depends(staff)):
  """Content of my courses: pending_review, published or rejected (all when empty)."""
  return await review_service.list_by_status(status.value if status else None, await staff_course_ids(user))

@router.get("/stats")
async def stats(user=Depends(get_current_user)):
  """Dashboard numbers: files, pending, approved, rejected, submissions, to_grade."""
  return await review_service.stats(user.id, user.role)

@router.put("/{content_id}/edit", response_model=ContentDraft)
async def edit_draft(content_id: int, data: ContentEdit, user=Depends(staff)):
  await _check_content(content_id, user)
  try:
    return _handle(await review_service.edit_draft(content_id, data.body, user.id))
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))

@router.post("/{content_id}/approve", response_model=ContentDraft)
async def approve(content_id: int, data: ReviewDecision, user=Depends(staff)):
  await _check_content(content_id, user)
  try:
    return _handle(await review_service.approve(content_id, data.comment, user.id))
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))

@router.post("/{content_id}/reject", response_model=ContentDraft)
async def reject(content_id: int, data: ReviewDecision, user=Depends(staff)):
  await _check_content(content_id, user)
  try:
    return _handle(await review_service.reject(content_id, data.comment, user.id))
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))

# ---- lecture slides ----
@router.get("/presentations", response_model=list[PresentationDraft])
async def list_presentations(status: ContentStatus | None = None, user=Depends(staff)):
  return await review_service.list_presentations(status.value if status else None, await staff_course_ids(user))

@router.put("/presentations/{presentation_id}/edit", response_model=PresentationDraft)
async def edit_presentation(presentation_id: int, data: ContentEdit, user=Depends(staff)):
  await _check_slides(presentation_id, user)
  try:
    return _handle(await review_service.edit_presentation(presentation_id, data.body, user.id))
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))

@router.post("/presentations/{presentation_id}/approve", response_model=PresentationDraft)
async def approve_presentation(presentation_id: int, data: ReviewDecision, user=Depends(staff)):
  await _check_slides(presentation_id, user)
  try:
    return _handle(await review_service.approve_presentation(presentation_id, data.comment, user.id))
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))

@router.post("/presentations/{presentation_id}/reject", response_model=PresentationDraft)
async def reject_presentation(presentation_id: int, data: ReviewDecision, user=Depends(staff)):
  await _check_slides(presentation_id, user)
  try:
    return _handle(await review_service.reject_presentation(presentation_id, data.comment, user.id))
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))
