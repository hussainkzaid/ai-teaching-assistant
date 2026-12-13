from fastapi import APIRouter, HTTPException

from app.schemas.content import ContentDraft
from app.schemas.review import ContentEdit, ReviewDecision
from app.services import review_service

router = APIRouter(prefix="/reviews", tags=["reviews"])


def _handle(result):
    if result is None:
        raise HTTPException(status_code=404, detail="Content not found")
    return result


@router.get("/pending", response_model=list[ContentDraft])
async def list_pending():
    return review_service.list_pending()


@router.put("/{content_id}/edit", response_model=ContentDraft)
async def edit_draft(content_id: int, data: ContentEdit):
    try:
        return _handle(review_service.edit_draft(content_id, data.body))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/{content_id}/approve", response_model=ContentDraft)
async def approve(content_id: int, data: ReviewDecision):
    try:
        return _handle(review_service.approve(content_id, data.comment))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/{content_id}/reject", response_model=ContentDraft)
async def reject(content_id: int, data: ReviewDecision):
    try:
        return _handle(review_service.reject(content_id, data.comment))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))