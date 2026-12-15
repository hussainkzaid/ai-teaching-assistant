"""Submission routes (students)

Owner: Role 3 - Backend / API
Does: Students see approved content and submit answers through an in-app form.

    GET  /tasks                      -> approved quizzes/exams/assignments and slides of my courses
                                        (model answers, rubrics, SQL setup and sources hidden)
    POST /tasks/{id}/submit {answers: {question_id: answer}}  -> my submission
    GET  /submissions/me             -> my submissions

mcq / true_false are graded at once. The rest get an AI suggestion in the background and show as
"pending" to the student until a doctor or TA approves the grade.
"""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import check_course_access, get_db, require_student
from app.db import repository as repo
from app.db.models import Submission, User
from app.services import grading
from app.services.records import (
    AI_TYPES, Names, assessment_record, not_found, parse_record_id, presentation_record, student_view,
    submission_dict,
)

router = APIRouter(tags=["Student"])


class SubmitIn(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)


@router.get("/tasks")
def tasks(user: User = Depends(require_student), db: Session = Depends(get_db)):
    names, out = Names(db), []
    done = set(db.scalars(select(Submission.assessment_id).where(Submission.student_id == user.id)))
    for course, _ in repo.list_user_courses(db, user.id):
        for a in repo.list_published_for_student(db, course.id):
            rec = student_view(assessment_record(db, a, names))
            rec["submitted"] = a.id in done
            out.append(rec)
        for p in repo.list_presentations(db, course.id, status="approved"):
            out.append(student_view(presentation_record(p, names)))
    return sorted(out, key=lambda r: r["created_at"] or "", reverse=True)


@router.post("/tasks/{record_id}/submit", status_code=status.HTTP_201_CREATED)
def submit(record_id: str, body: SubmitIn, background: BackgroundTasks,
           user: User = Depends(require_student), db: Session = Depends(get_db)):
    kind, aid = parse_record_id(record_id)
    if kind != "a":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "الشرائح مفيهاش تسليم.")
    a = repo.get_assessment(db, aid)
    if a is None:
        raise not_found("المحتوى")
    check_course_access(db, user, a.course_id)

    valid = {str(q.id): q.id for q in a.questions}
    unknown = sorted(set(body.answers) - set(valid))
    if unknown:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"أسئلة مش موجودة: {unknown}")
    # every question gets an answer row (empty if skipped) so it can be graded and the result released
    answers = {qid: (body.answers.get(key) or "").strip() for key, qid in valid.items()}
    sub = repo.submit_answers(db, a.id, user.id, answers)
    db.flush()
    sub = repo.get_submission(db, sub.id)
    grading.auto_grade(db, sub, a)
    db.commit()  # the background grader reads it with another session
    if any(q.qtype in AI_TYPES for q in a.questions):
        background.add_task(grading.ai_grade_in_background, sub.id)
    return submission_dict(db, sub, Names(db), for_student=True)


@router.get("/submissions/me")
def my_submissions(user: User = Depends(require_student), db: Session = Depends(get_db)):
    names = Names(db)
    ids = db.scalars(select(Submission.id).where(Submission.student_id == user.id)
                     .order_by(Submission.submitted_at.desc())).all()
    return [submission_dict(db, repo.get_submission(db, i), names, for_student=True) for i in ids]
