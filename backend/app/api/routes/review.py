from fastapi import APIRouter, Depends, HTTPException
from app.core.deps import get_current_user, require_role
from app.core.roles import Role
from app.schemas.content import ContentDraft
from app.schemas.review import ContentEdit, ReviewDecision
from app.services import review_service

router = APIRouter(prefix="/reviews", tags=["reviews"])

def _handle(result):
  if result is None:
    raise HTTPException(status_code=404, detail="Content not found")
  return result

@router.get(
    "/pending",
    response_model=list[ContentDraft],
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def list_pending():
  return await review_service.list_pending()

@router.put(
    "/{content_id}/edit",
    response_model=ContentDraft,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def edit_draft(content_id: int, data: ContentEdit):
  try:
    return _handle(await review_service.edit_draft(content_id, data.body))
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))

@router.post(
    "/{content_id}/approve",
    response_model=ContentDraft,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def approve(content_id: int, data: ReviewDecision):
  try:
    return _handle(await review_service.approve(content_id, data.comment))
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))

@router.post(
    "/{content_id}/reject",
    response_model=ContentDraft,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def reject(content_id: int, data: ReviewDecision):
  try:
    return _handle(await review_service.reject(content_id, data.comment))
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))
