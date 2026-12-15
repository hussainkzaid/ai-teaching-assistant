from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from app.core.deps import get_current_user, require_course_member, require_role, staff_course_ids
from app.core.roles import Role
from app.db import api_repository as repository
from app.schemas.submission import Submission, SubmissionCreate
from app.services import grade_service, submission_service

router = APIRouter(prefix="/submissions", tags=["submissions"])

@router.post(
    "/",
    response_model=Submission,
    status_code=status.HTTP_201_CREATED,
)
async def create_submission(data: SubmissionCreate, background: BackgroundTasks,
                            user=Depends(require_role(Role.student))):
  content = await repository.get_content(data.content_id)
  if content is None:
    raise HTTPException(status_code=404, detail="Content not found")
  await require_course_member(content.course_id, user)
  try:
    submission = await submission_service.create_submission(data, user.id)
  except ValueError as e:
    raise HTTPException(status_code=409, detail=str(e))
  # AI suggestion for the written / SQL answers, after the response is sent
  background.add_task(grade_service.propose_grade_in_background, submission.id)
  return submission

@router.get("/", response_model=list[Submission])
async def list_submissions(content_id: int | None = None, only_pending: bool = False,
                           user=Depends(require_role(Role.doctor, Role.ta))):
  """Doctor/TA: submissions of my courses (or of one content)."""
  course_ids = await staff_course_ids(user)
  if content_id is not None:
    content = await repository.get_content(content_id)
    if content is None:
      raise HTTPException(status_code=404, detail="Content not found")
    await require_course_member(content.course_id, user, staff=True)
  return await submission_service.list_submissions(course_ids, content_id, only_pending)

@router.get("/me", response_model=list[Submission])
async def my_submissions(user=Depends(require_role(Role.student))):
  """Student: my submissions. AI suggestions stay hidden until a doctor/TA approves them."""
  return await submission_service.my_submissions(user.id)

@router.get(
    "/{submission_id}",
    response_model=Submission,
)
async def get_submission(submission_id: int, user=Depends(get_current_user)):
  submission = await submission_service.get_submission(submission_id, for_student=user.role == Role.student)
  if submission is None:
    raise HTTPException(status_code=404, detail="Submission not found")
  if user.role == Role.student:
    if submission.student_id != user.id:
      raise HTTPException(status_code=404, detail="Submission not found")
  else:
    content = await repository.get_content(submission.content_id)
    await require_course_member(content.course_id, user, staff=True)
  return submission

@router.get(
    "/content/{content_id}",
    response_model=list[Submission],
)
async def list_content_submissions(content_id: int, user=Depends(require_role(Role.doctor, Role.ta))):
  content = await repository.get_content(content_id)
  if content is None:
    raise HTTPException(status_code=404, detail="Content not found")
  await require_course_member(content.course_id, user, staff=True)
  return await submission_service.list_content_submissions(content_id)
