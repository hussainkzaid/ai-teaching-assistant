from fastapi import APIRouter, Depends, HTTPException
from app.core.deps import get_current_user, require_course_member, require_role
from app.agents.workflow import WorkflowError
from app.core.roles import Role
from app.db import api_repository as repository
from app.schemas.grading import AcceptSuggestion, Grade, GradeApprove, GradeResult, QuestionGrade
from app.schemas.submission import Submission
from app.services.grading import (
    accept_suggestions,
    approve_grade,
    get_grade,
    get_student_result,
    grade_question,
    propose_grade,
)
router = APIRouter(prefix="/grading", tags=["grading"])
staff = require_role(Role.doctor, Role.ta)

async def _check(submission_id: int, user):
  """404 if missing; doctor/TA must be in the course; a student only sees their own."""
  sub = await repository.get_submission(submission_id)
  if sub is None:
    raise HTTPException(status_code=404, detail="Submission not found")
  if user.role == Role.student:
    if sub.student_id != user.id:
      raise HTTPException(status_code=404, detail="Submission not found")
  else:
    content = await repository.get_content(sub.content_id)
    await require_course_member(content.course_id, user, staff=True)
  return sub

@router.post(
    "/{submission_id}/propose",
    response_model=Grade,
)
async def propose_grade_route(submission_id: int, user=Depends(staff)):
  await _check(submission_id, user)
  try:
    grade = await propose_grade(submission_id)
  except WorkflowError as exc:
    raise HTTPException(status_code=502, detail=f"AI grading failed, try again. ({exc})")
  if grade is None:
    raise HTTPException(status_code=404, detail="Nothing to grade")
  return grade

@router.get(
    "/{submission_id}",
    response_model=Grade,
)
async def get_grade_route(submission_id: int, user=Depends(staff)):
  await _check(submission_id, user)
  grade = await get_grade(submission_id)
  if grade is None:
    raise HTTPException(status_code=404, detail="Grade not found")
  return grade

@router.post(
    "/{submission_id}/approve",
    response_model=Grade,
)
async def approve_grade_route(submission_id: int, data: GradeApprove, user=Depends(staff)):
  await _check(submission_id, user)
  grade = await approve_grade(submission_id, data, user.id)
  if grade is None:
    raise HTTPException(status_code=404, detail="Grade not found")
  return grade

@router.put("/{submission_id}/questions/{question_id}", response_model=Submission)
async def grade_question_route(submission_id: int, question_id: str, data: QuestionGrade, user=Depends(staff)):
  """The doctor/TA's grade for one question (final)."""
  await _check(submission_id, user)
  return await grade_question(submission_id, question_id, data.score, data.feedback, user.id)

@router.post("/{submission_id}/accept", response_model=Submission)
async def accept_route(submission_id: int, data: AcceptSuggestion, user=Depends(staff)):
  """Accept the AI suggestion for one question, or for all when question_id is empty."""
  await _check(submission_id, user)
  return await accept_suggestions(submission_id, user.id, data.question_id)

@router.get(
    "/{submission_id}/result",
    response_model=GradeResult,
)
async def get_student_result_route(submission_id: int, user=Depends(get_current_user)):
  await _check(submission_id, user)
  result = await get_student_result(submission_id)
  if result is None:
    raise HTTPException(status_code=404, detail="Result not available yet")
  return result
