from fastapi import APIRouter, HTTPException, status

from app.schemas.submission import Submission, SubmissionCreate
from app.services import submission_service

router = APIRouter(prefix="/submissions", tags=["submissions"])


@router.post("/", response_model=Submission, status_code=status.HTTP_201_CREATED)
async def create_submission(data: SubmissionCreate):
    try:
        submission = submission_service.create_submission(data)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if submission is None:
        raise HTTPException(status_code=404, detail="Content not found")
    return submission


@router.get("/{submission_id}", response_model=Submission)
async def get_submission(submission_id: int):
    submission = submission_service.get_submission(submission_id)
    if submission is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    return submission


@router.get("/content/{content_id}", response_model=list[Submission])
async def list_content_submissions(content_id: int):
    return submission_service.list_content_submissions(content_id)