"""Grading service

Owner: Role 3 - Backend / API (calls Role 7's graders through agents.workflow)
Does:
- mcq / true_false: graded at submit and approved at once (approver = who approved the assessment).
- short_answer / essay / sql: the AI suggests a grade (proposed_grades); a doctor or TA approves it.
- When every answer of a submission has an approved grade, the results are released.
"""

from __future__ import annotations

import logging
import unicodedata

from sqlalchemy.orm import Session

from app.agents.workflow import WorkflowError, run_task
from app.db import repository as repo
from app.db.models import Answer, Assessment, Submission
from app.db.session import get_sessionmaker
from app.services.records import AI_TYPES, AUTO_TYPES

log = logging.getLogger(__name__)

_TRUE = {"true", "t", "yes", "صح", "صحيح", "صواب"}
_FALSE = {"false", "f", "no", "خطأ", "خطا", "غلط"}


def _norm(text: str | None) -> str:
    return " ".join(unicodedata.normalize("NFKC", text or "").strip().casefold().split()).rstrip(".")


def _bool(text: str | None) -> bool | None:
    t = _norm(text)
    return True if t in _TRUE else False if t in _FALSE else None


def is_correct(qtype: str, given: str | None, model_answer: str) -> bool:
    if qtype == "true_false":
        g, m = _bool(given), _bool(model_answer)
        return g is not None and g == m
    return _norm(given) != "" and _norm(given) == _norm(model_answer)


def auto_grade(db: Session, sub: Submission, assessment: Assessment) -> None:
    approver = assessment.approved_by or assessment.created_by
    for a in sub.answers:
        q = a.question
        if q.qtype in AUTO_TYPES and a.approved_grade is None:
            score = q.max_score if is_correct(q.qtype, a.answer_text, q.answer_key) else 0
            repo.approve_grade(db, a.id, approver, score=score, feedback="")
    release_if_done(db, sub, approver)


def release_if_done(db: Session, sub: Submission, actor_id: int | None) -> None:
    db.flush()
    if sub.status != "released" and sub.answers and all(a.approved_grade is not None for a in sub.answers):
        repo.release_results(db, sub.id, actor_id)


def _ai_context(db: Session, a: Answer) -> tuple[str, dict]:
    q = a.question
    if q.qtype == "sql":
        return "grade_sql", {"query": a.answer_text, "max_points": float(q.max_score),
                             "test_case": repo.get_sql_test_case(db, q.id)}
    return "grade_text", {"question": q.prompt, "answer": a.answer_text, "max_points": float(q.max_score),
                          "rubric": q.rubric}


def ai_grade(db: Session, sub: Submission) -> int:
    """Ask the AI for a suggested grade on every AI-graded answer that has no approved grade.
    Failures are written to audit_log ("grade.ai_error") so the reviewer sees them. Returns how many succeeded."""
    done = 0
    for a in sub.answers:
        if a.question.qtype not in AI_TYPES or a.approved_grade is not None:
            continue
        try:
            task, context = _ai_context(db, a)
            r = run_task(task, context)
            repo.save_proposed_grade(db, a.id, r["score"], r["grader"], feedback=r["feedback"],
                                     explanation=r["explanation"], model_name=r["model_name"],
                                     details=r["details"])
            done += 1
        except (WorkflowError, repo.RepositoryError) as err:
            log.warning("AI grading failed for answer %s: %s", a.id, err)
            repo.log_action(db, None, "grade.ai_error", "answer", a.id, {"error": str(err)[:500]})
        db.flush()
    return done


def ai_grade_in_background(submission_id: int) -> None:
    """Run after the response is sent, with its own database session."""
    db = get_sessionmaker()()
    try:
        sub = repo.get_submission(db, submission_id)
        if sub is not None:
            ai_grade(db, sub)
            db.commit()
    except Exception:
        db.rollback()
        log.exception("Background grading crashed for submission %s", submission_id)
    finally:
        db.close()
