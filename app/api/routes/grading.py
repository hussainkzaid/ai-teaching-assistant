from fastapi import APIRouter, Depends, HTTPException
from app.core.deps import get_current_user, require_role
from app.core.roles import Role
from app.schemas.grading import Grade, GradeApprove, GradeResult
from app.services.grading import (
    approve_grade,
    get_grade,
    get_student_result,
    propose_grade,
)
router = APIRouter(prefix="/grading", tags=["grading"])

@router.post(
    "/{submission_id}/propose",
    response_model=Grade,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def propose_grade_route(submission_id: int):
  grade = await propose_grade(submission_id)
  if grade is None:
    raise HTTPException(status_code=404, detail="Submission not found")
  return grade

@router.get(
    "/{submission_id}",
    response_model=Grade,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def get_grade_route(submission_id: int):
  grade = await get_grade(submission_id)
  if grade is None:
    raise HTTPException(status_code=404, detail="Grade not found")
  return grade

@router.post(
    "/{submission_id}/approve",
    response_model=Grade,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def approve_grade_route(submission_id: int, data: GradeApprove):
  grade = await approve_grade(submission_id, data)
  if grade is None:
    raise HTTPException(status_code=404, detail="Grade not found")
  return grade

@router.get(
    "/{submission_id}/result",
    response_model=GradeResult,
    dependencies=[Depends(get_current_user)],
)
async def get_student_result_route(submission_id: int):
  result = await get_student_result(submission_id)
  if result is None:
    raise HTTPException(status_code=404, detail="Result not available yet")
  return result
