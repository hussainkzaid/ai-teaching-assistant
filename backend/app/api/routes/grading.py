"""Grading routes (doctor / TA)

Owner: Role 3 - Backend / API
Does: Review the AI's suggested grades, approve or change them. Results are released to the
student automatically once every answer of a submission has an approved grade.

    GET  /submissions?record_id=a12&only_pending=true   -> [submission]
    PUT  /submissions/{id}/grade/{question_id} {score, feedback}   manual grade (final)
    POST /submissions/{id}/approve {question_id | null}           accept the AI suggestion(s)
    POST /submissions/{id}/regrade                                 ask the AI again for answers not final yet

submission = {id, record_id, student, student_name, answers, results{question_id: {status, score, max,
              feedback, confidence, breakdown, ai_error, graded_by}}, total, max_total}
status: graded (final) | ai_graded (AI suggestion, needs approval) | pending (no grade yet)
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import check_course_access, get_db, require_staff
from app.db import repository as repo
from app.db.models import Assessment, Submission, User
from app.services import grading
from app.services.records import Names, needs_review, not_found, parse_record_id, submission_dict
from app.api.routes.reviews import staff_course_ids

router = APIRouter(prefix="/submissions", tags=["Grading"])


class GradeIn(BaseModel):
    score: float = Field(ge=0)
    feedback: str = ""


class ApproveIn(BaseModel):
    question_id: str | None = None


def _load(db: Session, user: User, submission_id: str) -> Submission:
    sub = repo.get_submission(db, int(submission_id)) if submission_id.isdigit() else None
    if sub is None:
        raise not_found("التسليم")
    check_course_access(db, user, sub.assessment.course_id, staff=True)
    return sub


def _answer(sub: Submission, question_id: str):
    for a in sub.answers:
        if str(a.question_id) == question_id:
            return a
    raise not_found("السؤال")


def _out(db: Session, sub: Submission) -> dict:
    db.flush()
    db.expire(sub)
    return submission_dict(db, repo.get_submission(db, sub.id), Names(db))


@router.get("")
def list_submissions(record_id: str | None = None, only_pending: bool = False,
                     user: User = Depends(require_staff), db: Session = Depends(get_db)):
    if record_id:
        kind, aid = parse_record_id(record_id)
        a = repo.get_assessment(db, aid, with_questions=False) if kind == "a" else None
        if a is None:
            raise not_found("المحتوى")
        check_course_access(db, user, a.course_id, staff=True)
        stmt = select(Submission.id).where(Submission.assessment_id == aid)
    else:
        stmt = (select(Submission.id).join(Assessment, Assessment.id == Submission.assessment_id)
                .where(Assessment.course_id.in_(staff_course_ids(db, user))))
    names = Names(db)
    subs = [submission_dict(db, repo.get_submission(db, i), names)
            for i in db.scalars(stmt.order_by(Submission.submitted_at.desc())).all()]
    return [s for s in subs if needs_review(s)] if only_pending else subs


@router.put("/{submission_id}/grade/{question_id}")
def grade_answer(submission_id: str, question_id: str, body: GradeIn,
                 user: User = Depends(require_staff), db: Session = Depends(get_db)):
    sub = _load(db, user, submission_id)
    a = _answer(sub, question_id)
    if body.score > float(a.question.max_score):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"الدرجة لازم تكون بين 0 و {float(a.question.max_score):g}.")
    repo.approve_grade(db, a.id, user.id, score=body.score, feedback=body.feedback.strip())
    grading.release_if_done(db, sub, user.id)
    return _out(db, sub)


@router.post("/{submission_id}/approve")
def approve(submission_id: str, body: ApproveIn | None = None,
            user: User = Depends(require_staff), db: Session = Depends(get_db)):
    sub = _load(db, user, submission_id)
    qid = body.question_id if body else None
    targets = [a for a in sub.answers
               if a.proposed_grades and a.approved_grade is None and qid in (None, str(a.question_id))]
    if qid is not None and not targets:
        raise HTTPException(status.HTTP_409_CONFLICT, "مفيش درجة مقترحة من الـ AI للسؤال ده. حط الدرجة بإيدك.")
    for a in targets:
        repo.approve_grade(db, a.id, user.id)  # accept the latest suggestion as-is
    grading.release_if_done(db, sub, user.id)
    return _out(db, sub)


@router.post("/{submission_id}/regrade")
def regrade(submission_id: str, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    sub = _load(db, user, submission_id)
    grading.ai_grade(db, sub)  # runs now: the reviewer is waiting for it
    return _out(db, sub)
