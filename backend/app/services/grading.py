import logging

from app.agents.workflow import WorkflowError, run_task
from app.db import api_repository as repository
from app.schemas.grading import GradeApprove

log = logging.getLogger(__name__)

async def propose_grade(submission_id: int):
  """AI suggestion for every answer that is not final yet (mcq/true_false are already graded).
  SQL answers are run on the course's SQL tables."""
  submission = await repository.get_submission(submission_id)
  if submission is None:
    return None
  content = await repository.get_content(submission.content_id)
  result = await run_task(
      "grade_submission",
      {"content": content.body, "answers": submission.answers,
       "sql_cases": await repository.sql_test_cases(submission_id)},
  )
  return await repository.save_proposed_grade(
      submission_id,
      score=result["score"],
      feedback=result["feedback"],
      details=result.get("details"),
  )

async def get_grade(submission_id: int):
  return await repository.get_grade(submission_id)

async def approve_grade(submission_id: int, data: GradeApprove, user_id: int | None = None):
  if await repository.get_grade(submission_id) is None:
    return None
  return await repository.approve_grade(
      submission_id,
      final_score=data.final_score,
      feedback=data.feedback,
      actor_id=user_id,
  )

async def grade_question(submission_id: int, question_id: str, score: float | None,
                         feedback: str | None, user_id: int):
  """One question: score=None accepts the AI suggestion, a number is the doctor's grade."""
  return await repository.approve_answer(submission_id, question_id, user_id, score=score, feedback=feedback)

async def accept_suggestions(submission_id: int, user_id: int, question_id: str | None = None):
  return await repository.accept_suggestions(submission_id, user_id, question_id)

async def get_student_result(submission_id: int):
  grade = await repository.get_grade(submission_id)
  if grade is None or grade.status != "approved":
    return None
  return grade

async def propose_grade_in_background(submission_id: int) -> None:
  """Used right after a student submits: a failure (no model key, model down) is logged,
  and the doctor/TA can run propose again from the grading page."""
  try:
    await propose_grade(submission_id)
  except WorkflowError as err:
    log.warning("AI grading failed for submission %s: %s", submission_id, err)
