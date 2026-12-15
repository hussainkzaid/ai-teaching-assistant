from app.agents.workflow import run_task
from app.db import repository
from app.schemas.grading import GradeApprove

async def propose_grade(submission_id: int):
  submission = await repository.get_submission(submission_id)
  if submission is None:
    return None
  content = await repository.get_content(submission.content_id)
  result = await run_task(
      "grade_submission",
      {"content": content.body, "answers": submission.answers},
  )
  return await repository.save_proposed_grade(
      submission_id,
      score=result["score"],
      feedback=result["feedback"],
  )

async def get_grade(submission_id: int):
  return await repository.get_grade(submission_id)

async def approve_grade(submission_id: int, data: GradeApprove):
  if await repository.get_grade(submission_id) is None:
    return None
  return await repository.approve_grade(
      submission_id,
      final_score=data.final_score,
      feedback=data.feedback,
  )

async def get_student_result(submission_id: int):
  grade = await repository.get_grade(submission_id)
  if grade is None or grade.status != "approved":
    return None
  return grade
