from fastapi import APIRouter, Depends, HTTPException, status
from app.core.deps import get_current_user, require_role
from app.core.roles import Role
from app.schemas.submission import Submission, SubmissionCreate
from app.services import submission_service

router = APIRouter(prefix="/submissions", tags=["submissions"])

@router.post(
    "/",
    response_model=Submission,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(get_current_user)],
)
async def create_submission(data: SubmissionCreate):
  try:
    submission = await submission_service.create_submission(data)
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))
  if submission is None:
    raise HTTPException(status_code=404, detail="Content not found")
  return submission

@router.get(
    "/{submission_id}",
    response_model=Submission,
    dependencies=[Depends(get_current_user)],
)
async def get_submission(submission_id: int):
  submission = await submission_service.get_submission(submission_id)
  if submission is None:
    raise HTTPException(status_code=404, detail="Submission not found")
  return submission

@router.get(
    "/content/{content_id}",
    response_model=list[Submission],
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def list_content_submissions(content_id: int):
  return await submission_service.list_content_submissions(content_id)
