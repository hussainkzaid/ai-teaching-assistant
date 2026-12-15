"""Review routes

Owner: Role 3 - Backend / API
Does: The human review queue for AI drafts, and the dashboard counters.

    GET  /reviews?status=pending_review|approved|rejected  -> [record]
    PUT  /reviews/{id}  {draft}                            edit a draft (title + questions / slides)
    POST /reviews/{id}/approve                             quizzes: approve + publish to students
    POST /reviews/{id}/reject  {reason}
    GET  /stats  -> {files, pending, approved, rejected, submissions, to_grade}
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import STAFF_ROLES, check_course_access, get_current_user, get_db, require_staff
from app.db import repository as repo
from app.db.models import Assessment, CourseFile, Presentation, Submission, User
from app.services.records import (
    ASSESSMENT_STATUS, PRESENTATION_STATUS, Names, assessment_record, course_dataset, not_found,
    parse_record_id, presentation_record, question_rows, slide_rows,
)

router = APIRouter(tags=["Reviews"])


class DraftIn(BaseModel):
    draft: dict[str, Any]


class RejectIn(BaseModel):
    reason: str = ""


def staff_course_ids(db: Session, user: User) -> list[int]:
    return [c.id for c, role in repo.list_user_courses(db, user.id) if role in STAFF_ROLES]


def load_record(db: Session, user: User, record_id: str) -> tuple[str, Assessment | Presentation]:
    """Find a record and check the user is doctor/TA of its course."""
    kind, rid = parse_record_id(record_id)
    obj = repo.get_assessment(db, rid) if kind == "a" else repo.get_presentation(db, rid)
    if obj is None:
        raise not_found("المحتوى")
    check_course_access(db, user, obj.course_id, staff=True)
    return kind, obj


def to_record(db: Session, kind: str, obj, names: Names) -> dict:
    return assessment_record(db, obj, names) if kind == "a" else presentation_record(obj, names)


@router.get("/reviews")
def list_records(status_filter: str | None = Query(None, alias="status"), user: User = Depends(require_staff),
                 db: Session = Depends(get_db)):
    return _list(db, user, status_filter)


def _list(db: Session, user: User, wanted: str | None) -> list[dict]:
    names, out = Names(db), []
    for cid in staff_course_ids(db, user):
        for a in repo.list_assessments(db, cid):
            if wanted is None or ASSESSMENT_STATUS[a.status] == wanted:
                out.append(assessment_record(db, a, names))
        for p in repo.list_presentations(db, cid):
            if wanted is None or PRESENTATION_STATUS[p.status] == wanted:
                out.append(presentation_record(p, names))
    return sorted(out, key=lambda r: r["created_at"] or "", reverse=True)


@router.put("/reviews/{record_id}")
def save_draft(record_id: str, body: DraftIn, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    kind, obj = load_record(db, user, record_id)
    draft = body.draft
    if kind == "a":
        dataset = course_dataset(db, obj.course_id)
        repo.update_draft_questions(db, obj.id, user.id,
                                    question_rows(draft.get("questions") or [], dataset.id if dataset else None))
    else:
        repo.update_presentation_slides(db, obj.id, user.id, slide_rows(draft.get("slides") or []))
    if (draft.get("title") or "").strip():
        obj.title = draft["title"].strip()[:200]
    db.flush()
    db.expire(obj)
    obj = repo.get_assessment(db, obj.id) if kind == "a" else repo.get_presentation(db, obj.id)
    return to_record(db, kind, obj, Names(db))


@router.post("/reviews/{record_id}/approve")
def approve(record_id: str, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    kind, obj = load_record(db, user, record_id)
    if kind == "a":
        repo.approve_assessment(db, obj.id, user.id)
        repo.publish_assessment(db, obj.id, user.id)  # "approved" on the frontend = visible to students
    else:
        repo.approve_presentation(db, obj.id, user.id)
    db.flush()
    return to_record(db, kind, obj, Names(db))


@router.post("/reviews/{record_id}/reject")
def reject(record_id: str, body: RejectIn, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    kind, obj = load_record(db, user, record_id)
    reason = body.reason.strip() or None
    if kind == "a":
        if obj.status == "published":
            raise HTTPException(status.HTTP_409_CONFLICT, "المحتوى ده اتنشر للطلاب خلاص ومينفعش يترفض.")
        repo.reject_assessment(db, obj.id, user.id, reason)
    else:
        repo.reject_presentation(db, obj.id, user.id, reason)
    db.flush()
    return to_record(db, kind, obj, Names(db))


@router.get("/stats")
def stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role not in STAFF_ROLES:
        course_ids = [c.id for c, _ in repo.list_user_courses(db, user.id)]
        published = sum(len(repo.list_published_for_student(db, cid)) for cid in course_ids)
        mine = db.scalar(select(func.count(Submission.id)).where(Submission.student_id == user.id)) or 0
        return {"files": 0, "pending": 0, "approved": published, "rejected": 0, "submissions": mine,
                "to_grade": 0}

    course_ids = staff_course_ids(db, user)
    records = _list(db, user, None)
    files = db.scalar(select(func.count(CourseFile.id)).where(CourseFile.course_id.in_(course_ids))) or 0
    subs = db.scalars(
        select(Submission).join(Assessment, Assessment.id == Submission.assessment_id)
        .where(Assessment.course_id.in_(course_ids))
    ).all()
    return {
        "files": files,
        "pending": sum(r["status"] == "pending_review" for r in records),
        "approved": sum(r["status"] == "approved" for r in records),
        "rejected": sum(r["status"] == "rejected" for r in records),
        "submissions": len(subs),
        "to_grade": sum(s.status == "submitted" for s in subs),
    }
