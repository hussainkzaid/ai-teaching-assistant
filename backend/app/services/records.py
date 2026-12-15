"""Records: database rows <-> the JSON shapes the frontend uses

Owner: Role 3 - Backend / API
Does: The only place that maps names between Role 6's schemas and Role 4's tables.

    Role 6 / frontend      database column
    question_text          questions.prompt
    question_type          questions.qtype
    options                questions.choices
    model_answer           questions.answer_key
    points                 questions.max_score
    sql_setup              the course SQL dataset (questions.sql_dataset_id); the model's own
                           sql_setup is never stored or run
    content_type           assessments.kind  (quiz | exam | assignment)

A "record" is what the review and student pages show:
    {id, kind: content|presentation, status: pending_review|approved|rejected,
     course_id, draft, created_by, reject_reason}
Record ids are "a<assessment id>" for quizzes/exams/assignments and "p<presentation id>" for slides.
"""

from __future__ import annotations

import copy
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import repository as repo
from app.db.models import Answer, Assessment, AuditLog, Presentation, SqlDataset, Submission, User

ASSESSMENT_STATUS = {"draft": "pending_review", "approved": "approved", "published": "approved",
                     "rejected": "rejected"}
PRESENTATION_STATUS = {"draft": "pending_review", "approved": "approved", "rejected": "rejected"}
API_TO_DB_STATUS = {"pending_review": "draft", "approved": "approved", "rejected": "rejected"}
AUTO_TYPES = ("mcq", "true_false")          # graded at submit
AI_TYPES = ("short_answer", "essay", "sql")  # AI suggests, staff approves
HIDDEN_FROM_STUDENTS = ("model_answer", "rubric", "sql_setup", "sources")


def not_found(what: str = "العنصر") -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} مش موجود.")


def parse_record_id(record_id: str) -> tuple[str, int]:
    """'a12' -> ('a', 12), 'p3' -> ('p', 3)."""
    if record_id and record_id[0] in "ap" and record_id[1:].isdigit():
        return record_id[0], int(record_id[1:])
    raise not_found("المحتوى")


def _num(value) -> float | None:
    return None if value is None else float(value)


def _iso(dt) -> str | None:
    return dt.isoformat() if dt else None


class Names:
    """Small per-request cache: user id -> username / full name."""

    def __init__(self, db: Session):
        self.db, self._users = db, {}

    def user(self, user_id: int | None) -> User | None:
        if user_id is None:
            return None
        if user_id not in self._users:
            self._users[user_id] = self.db.get(User, user_id)
        return self._users[user_id]

    def username(self, user_id: int | None) -> str | None:
        u = self.user(user_id)
        return u.username if u else None


# ---------------------------------------------------------------------------
# Draft (Role 6 shape) -> database rows
# ---------------------------------------------------------------------------
def question_rows(questions: list[dict[str, Any]], sql_dataset_id: int | None) -> list[dict[str, Any]]:
    rows = []
    for i, q in enumerate(questions, start=1):
        qtype = q.get("question_type")
        if qtype == "sql" and sql_dataset_id is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                f"السؤال {i} سؤال SQL، والمادة مفيهاش جداول SQL. الدكتور أو المعيد يضيفها الأول.")
        rows.append({
            "qtype": qtype,
            "prompt": q.get("question_text"),
            "choices": q.get("options") or None,
            "answer_key": q.get("model_answer"),
            "rubric": q.get("rubric") or None,
            "max_score": q.get("points"),
            "difficulty": q.get("difficulty"),
            "sources": q.get("sources") or None,
            "sql_dataset_id": sql_dataset_id if qtype == "sql" else None,
        })
    return rows


def slide_rows(slides: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"title": s.get("title"), "bullets": s.get("bullets"), "speaker_notes": s.get("speaker_notes"),
             "sources": s.get("sources") or None} for s in slides]


def draft_meta(draft: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {k: draft.get(k) for k in keys if draft.get(k) is not None}


def course_dataset(db: Session, course_id: int) -> SqlDataset | None:
    """The SQL tables used for this course's SQL questions: the newest dataset."""
    datasets = repo.list_sql_datasets(db, course_id)
    return max(datasets, key=lambda d: d.id) if datasets else None


# ---------------------------------------------------------------------------
# Database rows -> records
# ---------------------------------------------------------------------------
def assessment_record(db: Session, a: Assessment, names: Names) -> dict[str, Any]:
    meta = a.meta or {}
    datasets: dict[int, SqlDataset | None] = {}
    questions = []
    for q in sorted(a.questions, key=lambda x: x.position):
        sql_setup = None
        if q.sql_dataset_id:
            if q.sql_dataset_id not in datasets:
                datasets[q.sql_dataset_id] = db.get(SqlDataset, q.sql_dataset_id)
            ds = datasets[q.sql_dataset_id]
            sql_setup = ds.setup_sql if ds else None
        questions.append({
            "id": str(q.id),
            "question_text": q.prompt,
            "question_type": q.qtype,
            "options": q.choices or [],
            "model_answer": q.answer_key,
            "rubric": q.rubric or [],
            "sql_setup": sql_setup,
            "sources": q.sources or [],
            "difficulty": q.difficulty,
            "points": float(q.max_score),
        })
    draft = {
        "status": "draft",
        "course_id": str(a.course_id),
        "title": a.title,
        "content_type": a.kind,
        "topic": a.topic or ", ".join(a.topics or []),
        "difficulty": a.difficulty,
        "requested_questions": meta.get("requested_questions", len(questions)),
        "questions": questions,
        "warnings": meta.get("warnings", []),
        "generated_at": meta.get("generated_at") or _iso(a.created_at),
        "request": meta.get("request"),
    }
    return {
        "id": f"a{a.id}",
        "kind": "content",
        "status": ASSESSMENT_STATUS[a.status],
        "course_id": str(a.course_id),
        "draft": draft,
        "created_by": names.username(a.created_by),
        "reject_reason": a.reject_reason,
        "created_at": _iso(a.created_at),
    }


def presentation_record(p: Presentation, names: Names) -> dict[str, Any]:
    meta = p.meta or {}
    slides = [{"id": str(s.id), "number": s.number, "title": s.title, "bullets": s.bullets,
               "speaker_notes": s.speaker_notes or "", "sources": s.sources or []}
              for s in sorted(p.slides, key=lambda x: x.number)]
    draft = {
        "status": "draft",
        "course_id": str(p.course_id),
        "title": p.title,
        "topic": p.topic,
        "requested_slides": meta.get("requested_slides", len(slides)),
        "slides": slides,
        "warnings": meta.get("warnings", []),
        "generated_at": meta.get("generated_at") or _iso(p.created_at),
        "request": meta.get("request"),
    }
    return {
        "id": f"p{p.id}",
        "kind": "presentation",
        "status": PRESENTATION_STATUS[p.status],
        "course_id": str(p.course_id),
        "draft": draft,
        "created_by": names.username(p.created_by),
        "reject_reason": p.reject_reason,
        "created_at": _iso(p.created_at),
    }


def student_view(record: dict[str, Any]) -> dict[str, Any]:
    """What a student may see: no model answers, rubrics, SQL setup or sources."""
    out = copy.deepcopy(record)
    if out["kind"] == "content":
        for q in out["draft"]["questions"]:
            for hidden in HIDDEN_FROM_STUDENTS:
                q.pop(hidden, None)
    out["draft"].pop("request", None)
    out["draft"].pop("warnings", None)
    return out


# ---------------------------------------------------------------------------
# Submissions
# ---------------------------------------------------------------------------
def ai_errors(db: Session, answer_ids: list[int]) -> dict[int, str]:
    """Latest AI-grading error per answer (written to audit_log by the grading service)."""
    if not answer_ids:
        return {}
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.action == "grade.ai_error", AuditLog.entity_type == "answer",
               AuditLog.entity_id.in_(answer_ids))
        .order_by(AuditLog.id)
    ).all()
    return {r.entity_id: (r.details or {}).get("error", "AI grading failed") for r in rows}


def _breakdown(details: dict | None, max_points: float) -> list[dict[str, Any]]:
    details = details or {}
    if "criteria" in details:
        return [{"criterion": c["criterion"], "points": c["points"], "awarded": c["awarded"]}
                for c in details["criteria"]]
    cases = details.get("cases") or []
    if not cases:
        return []
    each = max_points / len(cases)
    return [{"criterion": f"Test case {c['case']}: {c['status']}", "points": each,
             "awarded": each if c["passed"] else 0.0} for c in cases]


def answer_result(a: Answer, names: Names, error: str | None) -> dict[str, Any]:
    mx = float(a.question.max_score)
    ag = a.approved_grade
    if ag is not None:
        return {"status": "graded", "score": float(ag.score), "max": mx, "feedback": ag.feedback or "",
                "graded_by": names.username(ag.approved_by)}
    if a.proposed_grades:
        pg = a.proposed_grades[-1]
        return {"status": "ai_graded", "score": float(pg.score), "max": mx, "feedback": pg.feedback or "",
                "explanation": pg.explanation, "confidence": None,
                "breakdown": _breakdown(pg.details, mx), "graded_by": "ai"}
    out = {"status": "pending", "score": None, "max": mx}
    if error:
        out["ai_error"] = error
    return out


def submission_dict(db: Session, sub: Submission, names: Names, for_student: bool = False) -> dict[str, Any]:
    answers = sorted(sub.answers, key=lambda x: x.question.position)
    errors = {} if for_student else ai_errors(db, [a.id for a in answers])
    student = names.user(sub.student_id)
    results = {}
    for a in answers:
        r = answer_result(a, names, errors.get(a.id))
        if for_student:
            if r["status"] == "ai_graded":
                r = {"status": "pending", "score": None, "max": r["max"]}
            for k in ("confidence", "breakdown", "ai_error", "graded_by", "explanation"):
                r.pop(k, None)
        results[str(a.question_id)] = r
    graded = [r for r in results.values() if r["status"] == "graded"]
    return {
        "id": str(sub.id),
        "record_id": f"a{sub.assessment_id}",
        "student": student.username if student else None,
        "student_name": student.full_name if student else None,
        "status": sub.status,
        "submitted_at": _iso(sub.submitted_at),
        "answers": {str(a.question_id): a.answer_text for a in answers},
        "results": results,
        "total": sum(r["score"] for r in graded),
        "max_total": sum(r["max"] for r in results.values()),
    }


def needs_review(sub_dict: dict[str, Any]) -> bool:
    return any(r["status"] in ("pending", "ai_graded") for r in sub_dict["results"].values())
