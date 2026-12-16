"""Async repository for the Backend (Role 3)

Owner: Role 4 - Database (built for Role 3's services)
Does: The async functions that app/services/*.py call, with the names they use, on top of
the tables and rules in repository.py. Each call runs in its own session in a worker thread
and commits at the end.

Names the Backend uses -> tables:
    content       -> assessments + questions  (body = Role 6 ContentDraft dict)
    presentation  -> presentations + slides   (body = Role 6 PresentationDraft dict)
    submission    -> submissions + answers
    grade         -> proposed_grades / approved_grades, one per answer

Content status (Backend) <-> assessments.status:
    pending_review <-> draft     published <-> approved / published     rejected <-> rejected

Objects come back as SimpleNamespace so the services can use attributes (content.status) and
FastAPI response models (from_attributes=True) can read them.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace as NS
from typing import Any, Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import repository as repo
from app.db.models import (
    Answer, Assessment, AuditLog, Course, CourseFile, CourseMember, Presentation, RevokedToken,
    SqlDataset, Submission, User,
)
from app.db.session import get_sessionmaker

STAFF = ("doctor", "ta")
AUTO_TYPES = ("mcq", "true_false")
HIDDEN_FROM_STUDENTS = ("model_answer", "rubric", "sql_setup", "sources")

_TO_API = {"draft": "pending_review", "approved": "published", "published": "published", "rejected": "rejected"}
_SLIDES_TO_API = {"draft": "pending_review", "approved": "published", "rejected": "rejected"}


# ---------------------------------------------------------------------------
# plumbing
# ---------------------------------------------------------------------------
async def _run(fn: Callable[[Session], Any]) -> Any:
    def work():
        db = get_sessionmaker()()
        try:
            out = fn(db)
            db.commit()
            return out
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    return await asyncio.to_thread(work)


def _f(x) -> float | None:
    return None if x is None else float(x)


# ---------------------------------------------------------------------------
# users and tokens
# ---------------------------------------------------------------------------
def _user(u: User | None) -> NS | None:
    if u is None:
        return None
    return NS(id=u.id, name=u.full_name, email=u.email, phone=u.phone or "", role=u.role,
              username=u.username, hashed_password=u.password_hash, is_active=u.is_active)


def _free_username(db: Session, email: str) -> str:
    base = re.sub(r"[^a-z0-9_.-]", "", email.split("@")[0].lower())[:40] or "user"
    name, n = base, 1
    while repo.get_user_by_username(db, name):
        n += 1
        name = f"{base}{n}"
    return name


async def get_user_by_email(email: str) -> NS | None:
    return await _run(lambda db: _user(repo.get_user_by_email(db, email)))


async def get_user_by_id(user_id: int) -> NS | None:
    return await _run(lambda db: _user(db.get(User, user_id)))


async def create_user(name: str, email: str, phone: str, role: str, hashed_password: str) -> NS:
    """The username (used by seed data and audit) is made from the email."""
    def fn(db):
        u = repo.create_user(db, _free_username(db, email), name, hashed_password, role=role, email=email)
        u.phone = phone
        if repo.list_courses(db):  # demo: join every course, like the seed users
            from app.core.config import settings
            if settings.AUTO_ENROLL_ON_SIGNUP:
                for c in repo.list_courses(db):
                    repo.add_member(db, c.id, u.id, role)
        db.flush()
        return _user(u)
    return await _run(fn)


async def is_token_revoked(jti: str) -> bool:
    return await _run(lambda db: db.get(RevokedToken, jti) is not None)


async def revoke_token(jti: str, expires_at: datetime) -> None:
    def fn(db):
        if db.get(RevokedToken, jti) is None:
            db.add(RevokedToken(jti=jti, expires_at=expires_at))
    await _run(fn)


# ---------------------------------------------------------------------------
# courses and membership
# ---------------------------------------------------------------------------
def _course(c: Course | None) -> NS | None:
    return None if c is None else NS(id=c.id, name=c.name, code=c.code)


async def list_courses(user_id: int | None = None) -> list[NS]:
    """All courses, or only the courses of one user."""
    def fn(db):
        if user_id is None:
            return [_course(c) for c in repo.list_courses(db)]
        return [_course(c) for c, _ in repo.list_user_courses(db, user_id)]
    return await _run(fn)


async def get_course(course_id: int) -> NS | None:
    return await _run(lambda db: _course(repo.get_course(db, course_id)))


async def create_course(name: str, code: str, creator_id: int | None = None) -> NS:
    def fn(db):
        c = repo.create_course(db, code.strip(), name.strip())
        if creator_id is not None:
            creator = db.get(User, creator_id)
            repo.add_member(db, c.id, creator_id, creator.role if creator else "doctor")
        return _course(c)
    return await _run(fn)


async def update_course(course_id: int, name: str, code: str) -> NS | None:
    def fn(db):
        c = repo.get_course(db, course_id)
        if c is None:
            return None
        c.name, c.code = name.strip(), code.strip()
        return _course(c)
    return await _run(fn)


async def delete_course(course_id: int) -> None:
    def fn(db):
        c = repo.get_course(db, course_id)
        if c is not None:
            db.delete(c)
    await _run(fn)


async def member_role(course_id: int, user_id: int) -> str | None:
    return await _run(lambda db: repo.get_member_role(db, course_id, user_id))


# ---------------------------------------------------------------------------
# SQL tables of a course (used by SQL questions and SQL grading)
# ---------------------------------------------------------------------------
def _newest_dataset(db: Session, course_id: int) -> SqlDataset | None:
    datasets = repo.list_sql_datasets(db, course_id)
    return max(datasets, key=lambda d: d.id) if datasets else None


async def get_sql_schema(course_id: int) -> NS:
    def fn(db):
        ds = _newest_dataset(db, course_id)
        return NS(ddl=repo.get_sql_schema_ddl(ds) if ds else "", dataset=ds.name if ds else None)
    return await _run(fn)


async def list_sql_datasets(course_id: int) -> list[NS]:
    return await _run(lambda db: [NS(id=d.id, name=d.name, created_at=d.created_at)
                                  for d in repo.list_sql_datasets(db, course_id)])


async def add_sql_dataset(course_id: int, user_id: int, name: str, setup_sql: str) -> NS:
    def fn(db):
        d = repo.create_sql_dataset(db, course_id, user_id, name, setup_sql)
        return NS(id=d.id, name=d.name, created_at=d.created_at, ddl=repo.get_sql_schema_ddl(d))
    return await _run(fn)


# ---------------------------------------------------------------------------
# files
# ---------------------------------------------------------------------------
def _file(f: CourseFile) -> NS:
    return NS(id=f.id, course_id=f.course_id, filename=f.filename, stored_path=f.storage_path,
              status=f.status, size=f.size_bytes or 0, chunks=f.chunks or 0, error=f.error,
              created_at=f.uploaded_at)


async def add_file(course_id: int, user_id: int | None, filename: str, stored_path: str,
                   mime_type: str | None, size: int) -> NS:
    return await _run(lambda db: _file(repo.add_course_file(db, course_id, user_id, filename, stored_path,
                                                             mime_type=mime_type, size_bytes=size)))


async def set_file_status(file_id: int, status: str, error: str | None = None, chunks: int | None = None) -> None:
    await _run(lambda db: repo.set_file_status(db, file_id, status, error=error, chunks=chunks))


async def list_files(course_id: int) -> list[NS]:
    return await _run(lambda db: [_file(f) for f in repo.list_course_files(db, course_id)])


async def get_file(file_id: int) -> NS | None:
    def fn(db):
        f = db.get(CourseFile, file_id)
        return _file(f) if f else None
    return await _run(fn)


async def delete_file(file_id: int, actor_id: int) -> NS | None:
    def fn(db):
        f = db.get(CourseFile, file_id)
        if f is None:
            return None
        out = _file(f)
        repo.delete_course_file(db, file_id, actor_id)
        return out
    return await _run(fn)


# ---------------------------------------------------------------------------
# content (quiz / exam / assignment)
# ---------------------------------------------------------------------------
def _question_rows(questions: list[dict], dataset_id: int | None) -> list[dict]:
    rows = []
    for i, q in enumerate(questions, start=1):
        qtype = q.get("question_type")
        if qtype == "sql" and dataset_id is None:
            raise repo.RepositoryError(f"Question {i} is a SQL question and the course has no SQL tables yet")
        rows.append({
            "qtype": qtype, "prompt": q.get("question_text"), "choices": q.get("options") or None,
            "answer_key": q.get("model_answer"), "rubric": q.get("rubric") or None,
            "max_score": q.get("points"), "difficulty": q.get("difficulty"),
            "sources": q.get("sources") or None,
            "sql_dataset_id": dataset_id if qtype == "sql" else None,
        })
    return rows


def _sources(raw) -> list[dict]:
    """Every source as {source_id, file_name, page, snippet}. Older rows (seed data) used {file, page}."""
    out = []
    for i, src in enumerate(raw or [], start=1):
        if not isinstance(src, dict):
            continue
        out.append({"source_id": src.get("source_id") or f"S{i}",
                    "file_name": src.get("file_name") or src.get("file"),
                    "page": src.get("page"), "snippet": src.get("snippet")})
    return out


def _body(db: Session, a: Assessment) -> dict:
    meta = a.meta or {}
    setups: dict[int, str | None] = {}
    questions = []
    for q in sorted(a.questions, key=lambda x: x.position):
        if q.sql_dataset_id and q.sql_dataset_id not in setups:
            ds = db.get(SqlDataset, q.sql_dataset_id)
            setups[q.sql_dataset_id] = ds.setup_sql if ds else None
        questions.append({
            "id": str(q.id), "question_text": q.prompt, "question_type": q.qtype,
            "options": q.choices or [], "model_answer": q.answer_key, "rubric": q.rubric or [],
            "sql_setup": setups.get(q.sql_dataset_id) if q.sql_dataset_id else None,
            "sources": _sources(q.sources), "difficulty": q.difficulty, "points": float(q.max_score),
        })
    return {
        "status": "draft", "course_id": str(a.course_id), "title": a.title, "content_type": a.kind,
        "topic": a.topic or "", "difficulty": a.difficulty,
        "requested_questions": meta.get("requested_questions", len(questions)),
        "questions": questions, "total_points": sum(q["points"] for q in questions),
        "warnings": meta.get("warnings", []),
        "generated_at": meta.get("generated_at") or (a.created_at.isoformat() if a.created_at else None),
        "request": meta.get("request"),
    }


def _content(db: Session, a: Assessment | None) -> NS | None:
    if a is None:
        return None
    difficulty = a.difficulty if a.difficulty in ("easy", "medium", "hard") else "medium"
    return NS(id=a.id, course_id=a.course_id, content_type=a.kind, topic=a.topic or a.title,
              difficulty=difficulty, status=_TO_API[a.status], body=_body(db, a),
              reject_reason=a.reject_reason, created_by=a.created_by, created_at=a.created_at)


async def create_content(course_id: int, content_type: str, topic: str, difficulty: str, body: dict,
                         status: str = "pending_review", created_by: int | None = None) -> NS:
    """body is Role 6's ContentDraft dict. Saved as a draft (= pending_review)."""
    def fn(db):
        ds = _newest_dataset(db, course_id)
        a = repo.save_draft(
            db, course_id, created_by, kind=body.get("content_type") or content_type,
            title=body.get("title") or topic, questions=_question_rows(body.get("questions") or [], ds.id if ds else None),
            difficulty=body.get("difficulty") or difficulty, topic=body.get("topic") or topic,
            meta={k: body[k] for k in ("warnings", "requested_questions", "generated_at", "request") if body.get(k) is not None},
        )
        db.flush()
        return _content(db, repo.get_assessment(db, a.id))
    return await _run(fn)


async def get_content(content_id: int) -> NS | None:
    return await _run(lambda db: _content(db, repo.get_assessment(db, content_id)))


async def list_content_by_course(course_id: int) -> list[NS]:
    return await _run(lambda db: [_content(db, a) for a in repo.list_assessments(db, course_id)])


async def list_content_by_status(status: str, course_ids: list[int] | None = None) -> list[NS]:
    def fn(db):
        ids = course_ids if course_ids is not None else [c.id for c in repo.list_courses(db)]
        out = []
        for cid in ids:
            out += [_content(db, a) for a in repo.list_assessments(db, cid) if _TO_API[a.status] == status]
        return out
    return await _run(fn)


async def update_content_body(content_id: int, body: dict, actor_id: int | None = None) -> NS | None:
    def fn(db):
        a = repo.get_assessment(db, content_id)
        if a is None:
            return None
        ds = _newest_dataset(db, a.course_id)
        repo.update_draft_questions(db, content_id, actor_id, _question_rows(body.get("questions") or [], ds.id if ds else None))
        if (body.get("title") or "").strip():
            a.title = body["title"].strip()[:200]
        db.flush()
        db.expire(a)
        return _content(db, repo.get_assessment(db, content_id))
    return await _run(fn)


async def update_content_status(content_id: int, status: str, actor_id: int | None = None,
                                reason: str | None = None) -> NS | None:
    """published = approve + publish to students (expected SQL results are saved on approve)."""
    def fn(db):
        a = repo.get_assessment(db, content_id)
        if a is None:
            return None
        if status == "published":
            repo.approve_assessment(db, content_id, actor_id)
            repo.publish_assessment(db, content_id, actor_id)
        elif status == "rejected":
            repo.reject_assessment(db, content_id, actor_id, reason)
        else:
            raise repo.RepositoryError(f"Cannot set status {status}")
        db.flush()
        return _content(db, a)
    return await _run(fn)


async def delete_content(content_id: int) -> None:
    def fn(db):
        a = db.get(Assessment, content_id)
        if a is not None:
            db.delete(a)
    await _run(fn)


async def add_review_log(content_id: int, decision: str, comment: str | None = None,
                         actor_id: int | None = None, kind: str = "assessment") -> None:
    await _run(lambda db: repo.log_action(db, actor_id, f"{kind}.review", kind, content_id,
                                          {"decision": decision, "comment": comment}))


def _student_body(body: dict) -> dict:
    out = {**body, "questions": [{k: v for k, v in q.items() if k not in HIDDEN_FROM_STUDENTS}
                                 for q in body.get("questions", [])]}
    out.pop("request", None)
    out.pop("warnings", None)
    return out


async def list_published_for_student(user_id: int) -> list[NS]:
    """Published content of the student's courses, model answers hidden."""
    def fn(db):
        done = set(db.scalars(select(Submission.assessment_id).where(Submission.student_id == user_id)))
        out = []
        for c, _ in repo.list_user_courses(db, user_id):
            for a in repo.list_published_for_student(db, c.id):
                item = _content(db, a)
                item.body = _student_body(item.body)
                item.submitted = a.id in done
                out.append(item)
        return out
    return await _run(fn)


# ---------------------------------------------------------------------------
# presentations (lecture slides)
# ---------------------------------------------------------------------------
def _presentation(p: Presentation | None) -> NS | None:
    if p is None:
        return None
    meta = p.meta or {}
    slides = [{"id": str(s.id), "number": s.number, "title": s.title, "bullets": s.bullets,
               "speaker_notes": s.speaker_notes or "", "sources": _sources(s.sources)}
              for s in sorted(p.slides, key=lambda x: x.number)]
    body = {"status": "draft", "course_id": str(p.course_id), "title": p.title, "topic": p.topic,
            "requested_slides": meta.get("requested_slides", len(slides)), "slides": slides,
            "warnings": meta.get("warnings", []), "generated_at": meta.get("generated_at"),
            "request": meta.get("request")}
    return NS(id=p.id, course_id=p.course_id, topic=p.topic, status=_SLIDES_TO_API[p.status], body=body,
              reject_reason=p.reject_reason, created_by=p.created_by, created_at=p.created_at)


def _slide_rows(slides: list[dict]) -> list[dict]:
    return [{"title": s.get("title"), "bullets": s.get("bullets"), "speaker_notes": s.get("speaker_notes"),
             "sources": s.get("sources") or None} for s in slides]


async def create_presentation(course_id: int, body: dict, created_by: int | None) -> NS:
    def fn(db):
        p = repo.save_presentation_draft(
            db, course_id, created_by, title=body.get("title") or body.get("topic", ""),
            topic=body.get("topic", ""), slides=_slide_rows(body.get("slides") or []),
            meta={k: body[k] for k in ("warnings", "requested_slides", "generated_at", "request") if body.get(k) is not None},
        )
        db.flush()
        return _presentation(repo.get_presentation(db, p.id))
    return await _run(fn)


async def get_presentation(presentation_id: int) -> NS | None:
    return await _run(lambda db: _presentation(repo.get_presentation(db, presentation_id)))


async def list_presentations(course_ids: list[int], status: str | None = None) -> list[NS]:
    def fn(db):
        out = []
        for cid in course_ids:
            for p in repo.list_presentations(db, cid):
                item = _presentation(p)
                if status is None or item.status == status:
                    out.append(item)
        return out
    return await _run(fn)


async def update_presentation_body(presentation_id: int, body: dict, actor_id: int) -> NS | None:
    def fn(db):
        p = repo.get_presentation(db, presentation_id)
        if p is None:
            return None
        repo.update_presentation_slides(db, presentation_id, actor_id, _slide_rows(body.get("slides") or []))
        if (body.get("title") or "").strip():
            p.title = body["title"].strip()[:200]
        db.flush()
        db.expire(p)
        return _presentation(repo.get_presentation(db, presentation_id))
    return await _run(fn)


async def update_presentation_status(presentation_id: int, status: str, actor_id: int,
                                     reason: str | None = None) -> NS | None:
    def fn(db):
        p = repo.get_presentation(db, presentation_id)
        if p is None:
            return None
        if status == "published":
            repo.approve_presentation(db, presentation_id, actor_id)
        elif status == "rejected":
            repo.reject_presentation(db, presentation_id, actor_id, reason)
        else:
            raise repo.RepositoryError(f"Cannot set status {status}")
        db.flush()
        return _presentation(p)
    return await _run(fn)


# ---------------------------------------------------------------------------
# submissions and grades (one grade per answer; the Backend's "grade" is their sum)
# ---------------------------------------------------------------------------
def _answer_result(a: Answer) -> dict:
    mx = float(a.question.max_score)
    if a.approved_grade is not None:
        ag = a.approved_grade
        return {"status": "graded", "score": float(ag.score), "max": mx, "feedback": ag.feedback or ""}
    if a.proposed_grades:
        pg = a.proposed_grades[-1]
        return {"status": "ai_graded", "score": float(pg.score), "max": mx, "feedback": pg.feedback or "",
                "breakdown": (pg.details or {}).get("criteria", [])}
    return {"status": "pending", "score": None, "max": mx}


def _submission(db: Session, s: Submission | None, for_student: bool = False) -> NS | None:
    if s is None:
        return None
    answers = sorted(s.answers, key=lambda x: x.question.position)
    student = db.get(User, s.student_id)
    results = {}
    for a in answers:
        r = _answer_result(a)
        if for_student and r["status"] == "ai_graded":
            r = {"status": "pending", "score": None, "max": r["max"]}
        results[str(a.question_id)] = r
    graded = [r["score"] for r in results.values() if r["status"] == "graded"]
    return NS(
        id=s.id, content_id=s.assessment_id, student_id=s.student_id,
        student=student.username if student else None, student_name=student.full_name if student else None,
        status=s.status, answers=[{"question_id": str(a.question_id), "answer": a.answer_text} for a in answers],
        results=results, total=sum(graded), max_total=sum(r["max"] for r in results.values()),
        submitted_at=s.submitted_at,
    )


def _auto_grade(db: Session, sub: Submission, a: Assessment) -> None:
    """mcq / true_false: graded and approved at submit (approver = who approved the content)."""
    approver = a.approved_by or a.created_by
    for ans in sub.answers:
        q = ans.question
        if q.qtype in AUTO_TYPES and ans.approved_grade is None and approver is not None:
            ok = " ".join(ans.answer_text.strip().casefold().split()) == " ".join(q.answer_key.strip().casefold().split())
            repo.approve_grade(db, ans.id, approver, score=q.max_score if ok and ans.answer_text.strip() else 0, feedback="")
    _release_if_done(db, sub, approver)


def _release_if_done(db: Session, sub: Submission, actor_id: int | None) -> None:
    db.flush()
    if sub.status != "released" and sub.answers and all(x.approved_grade is not None for x in sub.answers):
        repo.release_results(db, sub.id, actor_id)
        db.flush()  # callers expire() the submission next; unflushed changes would be lost


async def create_submission(content_id: int, answers: list[dict], student_id: int) -> NS:
    """answers = [{question_id, answer}]. Every question gets an answer row (empty if skipped)."""
    def fn(db):
        a = repo.get_assessment(db, content_id)
        if a is None:
            raise repo.RepositoryError("Content not found")
        given = {str(x.get("question_id")): (x.get("answer") or "").strip() for x in answers}
        valid = {str(q.id): q.id for q in a.questions}
        unknown = sorted(set(given) - set(valid))
        if unknown:
            raise repo.RepositoryError(f"Unknown question ids: {unknown}")
        sub = repo.submit_answers(db, content_id, student_id, {qid: given.get(key, "") for key, qid in valid.items()})
        db.flush()
        sub = repo.get_submission(db, sub.id)
        _auto_grade(db, sub, a)
        return _submission(db, sub, for_student=True)
    return await _run(fn)


async def get_submission(submission_id: int, for_student: bool = False) -> NS | None:
    return await _run(lambda db: _submission(db, repo.get_submission(db, submission_id), for_student))


async def list_submissions_by_content(content_id: int) -> list[NS]:
    def fn(db):
        ids = db.scalars(select(Submission.id).where(Submission.assessment_id == content_id)
                         .order_by(Submission.submitted_at.desc())).all()
        return [_submission(db, repo.get_submission(db, i)) for i in ids]
    return await _run(fn)


async def list_submissions(course_ids: list[int]) -> list[NS]:
    def fn(db):
        ids = db.scalars(select(Submission.id).join(Assessment, Assessment.id == Submission.assessment_id)
                         .where(Assessment.course_id.in_(course_ids)).order_by(Submission.submitted_at.desc())).all()
        return [_submission(db, repo.get_submission(db, i)) for i in ids]
    return await _run(fn)


async def list_my_submissions(student_id: int) -> list[NS]:
    def fn(db):
        ids = db.scalars(select(Submission.id).where(Submission.student_id == student_id)
                         .order_by(Submission.submitted_at.desc())).all()
        return [_submission(db, repo.get_submission(db, i), for_student=True) for i in ids]
    return await _run(fn)


def _grade(db: Session, s: Submission | None) -> NS | None:
    if s is None:
        return None
    proposed = [a.proposed_grades[-1] for a in s.answers if a.proposed_grades]
    approved = [a.approved_grade for a in s.answers if a.approved_grade is not None]
    if not proposed and not approved:
        return None
    all_done = bool(s.answers) and len(approved) == len(s.answers)
    return NS(
        submission_id=s.id,
        status="approved" if all_done else "proposed",
        proposed_score=sum(float(p.score) for p in proposed) if proposed else None,
        proposed_feedback="\n".join(p.feedback for p in proposed if p.feedback) or None,
        final_score=sum(float(g.score) for g in approved) if all_done else None,
        feedback="\n".join(g.feedback for g in approved if g.feedback) or None,
    )


async def save_proposed_grade(submission_id: int, score: float, feedback: str | None = None,
                              details: list[dict] | None = None) -> NS | None:
    """details = per-question results from run_task("grade_submission"). Each is stored on its answer.
    Answers that already have an approved grade (e.g. mcq) are left as they are."""
    def fn(db):
        s = repo.get_submission(db, submission_id)
        if s is None:
            return None
        by_q = {str(d["question_id"]): d for d in (details or [])}
        for a in s.answers:
            d = by_q.get(str(a.question_id))
            if d is None or a.approved_grade is not None or d.get("needs_review"):
                continue
            mx = a.question.max_score
            score_q = min(max(Decimal(str(d["score"])), Decimal(0)), mx)
            repo.save_proposed_grade(db, a.id, score_q, "ai_sql" if a.question.qtype == "sql" else "ai_text",
                                     feedback=d.get("feedback"), details={"criteria": d.get("breakdown", [])})
        db.flush()
        db.expire(s)
        return _grade(db, repo.get_submission(db, submission_id))
    return await _run(fn)


async def get_grade(submission_id: int) -> NS | None:
    return await _run(lambda db: _grade(db, repo.get_submission(db, submission_id)))


async def approve_grade(submission_id: int, final_score: float, feedback: str | None = None,
                        actor_id: int | None = None) -> NS | None:
    """Approve the whole submission. If final_score equals the suggested total, every suggestion is
    accepted as-is; otherwise each answer's suggestion is scaled by final_score / suggested total
    (kept inside 0..max of the question). Use approve_answer to set one question exactly."""
    def fn(db):
        s = repo.get_submission(db, submission_id)
        if s is None:
            return None
        open_answers = [a for a in s.answers if a.approved_grade is None]
        fixed = sum(float(a.approved_grade.score) for a in s.answers if a.approved_grade is not None)
        suggested = sum(float(a.proposed_grades[-1].score) for a in open_answers if a.proposed_grades)
        target = max(final_score - fixed, 0.0)
        ratio = 1.0 if abs(target - suggested) < 1e-9 or suggested == 0 else target / suggested
        for a in open_answers:
            base = float(a.proposed_grades[-1].score) if a.proposed_grades else 0.0
            value = min(max(base * ratio, 0.0), float(a.question.max_score))
            repo.approve_grade(db, a.id, actor_id, score=round(value * 4) / 4,
                               feedback=(a.proposed_grades[-1].feedback if a.proposed_grades else None))
        if feedback:
            repo.log_action(db, actor_id, "grade.feedback", "submission", s.id, {"feedback": feedback})
        _release_if_done(db, s, actor_id)
        db.expire(s)
        return _grade(db, repo.get_submission(db, submission_id))
    return await _run(fn)


async def approve_answer(submission_id: int, question_id: str, actor_id: int,
                         score: float | None = None, feedback: str | None = None) -> NS | None:
    """One question: score=None accepts the AI suggestion, a number sets the grade by hand."""
    def fn(db):
        s = repo.get_submission(db, submission_id)
        if s is None:
            return None
        ans = next((a for a in s.answers if str(a.question_id) == str(question_id)), None)
        if ans is None:
            raise repo.RepositoryError(f"Question {question_id} is not in this submission")
        repo.approve_grade(db, ans.id, actor_id, score=score, feedback=feedback)
        _release_if_done(db, s, actor_id)
        db.expire(s)
        return _submission(db, repo.get_submission(db, submission_id))
    return await _run(fn)


async def accept_suggestions(submission_id: int, actor_id: int, question_id: str | None = None) -> NS | None:
    def fn(db):
        s = repo.get_submission(db, submission_id)
        if s is None:
            return None
        for a in s.answers:
            if a.proposed_grades and a.approved_grade is None and question_id in (None, str(a.question_id)):
                repo.approve_grade(db, a.id, actor_id)
        _release_if_done(db, s, actor_id)
        db.expire(s)
        return _submission(db, repo.get_submission(db, submission_id))
    return await _run(fn)


async def sql_test_cases(submission_id: int) -> dict[str, dict]:
    """{question_id: test case} for the SQL answers of a submission (expected rows saved at approve)."""
    def fn(db):
        s = repo.get_submission(db, submission_id)
        out = {}
        for a in (s.answers if s else []):
            if a.question.qtype == "sql" and a.question.sql_expected_rows is not None:
                out[str(a.question_id)] = repo.get_sql_test_case(db, a.question_id)
        return out
    return await _run(fn)


# ---------------------------------------------------------------------------
# dashboard
# ---------------------------------------------------------------------------
async def stats(user_id: int, role: str) -> dict:
    def fn(db):
        courses = [c.id for c, r in repo.list_user_courses(db, user_id)]
        if role not in STAFF:
            published = sum(len(repo.list_published_for_student(db, cid)) for cid in courses)
            mine = db.scalar(select(func.count(Submission.id)).where(Submission.student_id == user_id)) or 0
            return {"files": 0, "pending": 0, "approved": published, "rejected": 0, "submissions": mine, "to_grade": 0}
        contents = [a for cid in courses for a in repo.list_assessments(db, cid)]
        slides = [p for cid in courses for p in repo.list_presentations(db, cid)]
        statuses = [_TO_API[a.status] for a in contents] + [_SLIDES_TO_API[p.status] for p in slides]
        subs = db.scalars(select(Submission).join(Assessment, Assessment.id == Submission.assessment_id)
                          .where(Assessment.course_id.in_(courses))).all()
        files = db.scalar(select(func.count(CourseFile.id)).where(CourseFile.course_id.in_(courses))) or 0
        return {"files": files, "pending": statuses.count("pending_review"), "approved": statuses.count("published"),
                "rejected": statuses.count("rejected"), "submissions": len(subs),
                "to_grade": sum(s.status == "submitted" for s in subs)}
    return await _run(fn)
