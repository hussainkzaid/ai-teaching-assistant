# from app.agents.workflow import run_task
from app.db import repository
from app.schemas.grade import GradeApprove


async def propose_grade(submission_id: int):
    submission = repository.get_submission(submission_id)
    if submission is None:
        return None
    content = repository.get_content(submission.content_id)
    result = await run_task(
        "grade_submission",
        {"content": content.body, "answers": submission.answers},
    )
    return repository.save_proposed_grade(
        submission_id,
        score=result["score"],
        feedback=result["feedback"],
    )


def get_grade(submission_id: int):
    return repository.get_grade(submission_id)


def approve_grade(submission_id: int, data: GradeApprove):
    if repository.get_grade(submission_id) is None:
        return None
    return repository.approve_grade(
        submission_id,
        final_score=data.final_score,
        feedback=data.feedback,
    )


def get_student_result(submission_id: int):
    grade = repository.get_grade(submission_id)
    if grade is None or grade.status != "approved":
        return None
    return grade