"""Repository

Owner: Role 4 - Database / Data
Does: Read / write functions used by the API layer (Role 3) only.

Rules:
- Only Role 3 (Backend / API) imports this module. The AI workflow, RAG and grading code
  never touch the database directly; they return data and the API layer saves it.
- Functions here do NOT commit. The caller's session (get_session) commits once per request.
  They call flush() when the caller needs generated ids right away.
- Permission checks (who may approve what) are done in the API layer. These functions only
  enforce data rules (e.g. you can't publish a draft that wasn't approved).
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterable, Sequence
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    Answer,
    ApprovedGrade,
    Assessment,
    AuditLog,
    Course,
    CourseFile,
    CourseMember,
    Presentation,
    ProposedGrade,
    Question,
    Slide,
    SqlDataset,
    Submission,
    User,
)


class RepositoryError(ValueError):
    """Raised when a request breaks a data rule. The API layer maps it to HTTP 400/409."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------
def log_action(
    db: Session,
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id, action=action, entity_type=entity_type, entity_id=entity_id, details=details
    )
    db.add(entry)
    return entry


def list_audit(db: Session, entity_type: str | None = None, entity_id: int | None = None, limit: int = 100) -> Sequence[AuditLog]:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    return db.scalars(stmt).all()


# ---------------------------------------------------------------------------
# Users and courses
# ---------------------------------------------------------------------------
def create_user(
    db: Session,
    username: str,
    full_name: str,
    password_hash: str,
    role: str = "student",
    email: str | None = None,
) -> User:
    username = username.strip().lower()
    if get_user_by_username(db, username):
        raise RepositoryError(f"Username {username} is already taken")
    if email:
        email = email.strip().lower()
        if get_user_by_email(db, email):
            raise RepositoryError(f"User with email {email} already exists")
    user = User(username=username, full_name=full_name, password_hash=password_hash, role=role, email=email or None)
    db.add(user)
    db.flush()
    return user


def get_user(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_user_by_username(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username.strip().lower()))


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))


def list_courses(db: Session) -> Sequence[Course]:
    return db.scalars(select(Course).order_by(Course.code)).all()


def create_course(db: Session, code: str, name: str) -> Course:
    course = Course(code=code.strip().upper(), name=name)
    db.add(course)
    db.flush()
    return course


def get_course(db: Session, course_id: int) -> Course | None:
    return db.get(Course, course_id)


def add_member(db: Session, course_id: int, user_id: int, role: str) -> CourseMember:
    existing = db.scalar(
        select(CourseMember).where(CourseMember.course_id == course_id, CourseMember.user_id == user_id)
    )
    if existing:
        existing.role = role
        return existing
    member = CourseMember(course_id=course_id, user_id=user_id, role=role)
    db.add(member)
    db.flush()
    return member


def get_member_role(db: Session, course_id: int, user_id: int) -> str | None:
    """Returns "doctor" | "ta" | "student", or None if the user is not in the course."""
    return db.scalar(
        select(CourseMember.role).where(CourseMember.course_id == course_id, CourseMember.user_id == user_id)
    )


def list_user_courses(db: Session, user_id: int) -> list[tuple[Course, str]]:
    """Courses the user belongs to, with their role in each."""
    rows = db.execute(
        select(Course, CourseMember.role)
        .join(CourseMember, CourseMember.course_id == Course.id)
        .where(CourseMember.user_id == user_id)
        .order_by(Course.code)
    ).all()
    return [(course, role) for course, role in rows]


# ---------------------------------------------------------------------------
# Course files
# ---------------------------------------------------------------------------
def add_course_file(
    db: Session,
    course_id: int,
    uploaded_by: int,
    filename: str,
    storage_path: str,
    mime_type: str | None = None,
    size_bytes: int | None = None,
) -> CourseFile:
    f = CourseFile(
        course_id=course_id,
        uploaded_by=uploaded_by,
        filename=filename,
        storage_path=storage_path,
        mime_type=mime_type,
        size_bytes=size_bytes,
    )
    db.add(f)
    db.flush()
    log_action(db, uploaded_by, "file.upload", "course_file", f.id, {"filename": filename})
    return f


def set_file_status(db: Session, file_id: int, status: str, error: str | None = None,
                    chunks: int | None = None) -> CourseFile:
    f = db.get(CourseFile, file_id)
    if f is None:
        raise RepositoryError(f"File {file_id} not found")
    f.status = status
    f.error = error
    if chunks is not None:
        f.chunks = chunks
    return f


def list_course_files(db: Session, course_id: int) -> Sequence[CourseFile]:
    return db.scalars(
        select(CourseFile).where(CourseFile.course_id == course_id).order_by(CourseFile.uploaded_at.desc())
    ).all()


def delete_course_file(db: Session, file_id: int, actor_id: int) -> CourseFile | None:
    """Deletes the DB row and returns it, so the caller can also remove the stored file and its vectors."""
    f = db.get(CourseFile, file_id)
    if f is None:
        return None
    log_action(db, actor_id, "file.delete", "course_file", f.id, {"filename": f.filename})
    db.delete(f)
    return f


# ---------------------------------------------------------------------------
# SQL datasets
# ---------------------------------------------------------------------------
def _load_dataset(setup_sql: str) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(setup_sql)
    except sqlite3.Error as err:
        conn.close()
        raise RepositoryError(f"Dataset SQL does not run: {err}") from err
    return conn


def create_sql_dataset(db: Session, course_id: int, created_by: int, name: str, setup_sql: str) -> SqlDataset:
    """Doctor/TA saves the course's practice database. The script is test-run first."""
    conn = _load_dataset(setup_sql)
    try:
        tables = conn.execute("SELECT count(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0]
    finally:
        conn.close()
    if tables == 0:
        raise RepositoryError("Dataset SQL must create at least one table")
    ds = SqlDataset(course_id=course_id, created_by=created_by, name=name.strip(), setup_sql=setup_sql)
    db.add(ds)
    db.flush()
    log_action(db, created_by, "sql_dataset.create", "sql_dataset", ds.id, {"name": ds.name})
    return ds


def get_sql_dataset(db: Session, dataset_id: int) -> SqlDataset | None:
    return db.get(SqlDataset, dataset_id)


def list_sql_datasets(db: Session, course_id: int) -> Sequence[SqlDataset]:
    return db.scalars(select(SqlDataset).where(SqlDataset.course_id == course_id).order_by(SqlDataset.name)).all()


def get_sql_schema_ddl(dataset: SqlDataset) -> str:
    """Only the CREATE TABLE statements (no data). Role 6 sends this to the model as sql_schema_ddl,
    so generated questions use the real tables."""
    conn = _load_dataset(dataset.setup_sql)
    try:
        rows = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table' ORDER BY name").fetchall()
    finally:
        conn.close()
    return ";\n".join(r[0] for r in rows) + ";"


def run_reference_query(setup_sql: str, query: str, timeout_s: float = 2.0, max_rows: int = 1000) -> list[list]:
    """Run the approved model answer on the dataset and return its rows. Read-only and time-limited.
    Only used for instructor-approved queries; student queries go through Role 7's sandbox."""
    conn = _load_dataset(setup_sql)
    try:
        conn.execute("PRAGMA query_only = ON")
        deadline = time.monotonic() + timeout_s
        conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
        try:
            rows = conn.execute(query).fetchmany(max_rows + 1)
        except sqlite3.Error as err:
            raise RepositoryError(str(err)) from err
        if len(rows) > max_rows:
            raise RepositoryError(f"returns more than {max_rows} rows")
        return [list(r) for r in rows]
    finally:
        conn.close()


def get_sql_test_case(db: Session, question_id: int) -> dict[str, Any]:
    """Everything Role 7's SQLJudge needs for one approved SQL question:
    SQLTestCase(name=..., setup_sql=..., expected_rows=tuple(tuple(r) for r in rows), ordered=...)."""
    q = db.get(Question, question_id)
    if q is None or q.qtype != "sql":
        raise RepositoryError(f"Question {question_id} is not a SQL question")
    if q.sql_expected_rows is None:
        raise RepositoryError("Expected rows are filled when the assessment is approved")
    dataset = db.get(SqlDataset, q.sql_dataset_id)
    return {
        "name": f"question_{q.id}",
        "setup_sql": dataset.setup_sql,
        "expected_rows": [list(r) for r in q.sql_expected_rows],
        "ordered": "order by" in q.answer_key.lower(),
    }


# ---------------------------------------------------------------------------
# Assessments (quiz / exam / task)
# ---------------------------------------------------------------------------
def save_draft(
    db: Session,
    course_id: int,
    created_by: int,
    kind: str,
    title: str,
    questions: Iterable[dict[str, Any]],
    difficulty: str = "mixed",
    topics: list[str] | None = None,
    generated_by_ai: bool = True,
    topic: str | None = None,
    meta: dict[str, Any] | None = None,
) -> Assessment:
    """Save an AI draft (from Role 6's DraftQuiz, converted to dicts by the API layer).

    Each question dict uses Question's column names:
    qtype, prompt, answer_key, and optionally difficulty, choices, rubric, max_score, sources.
    SQL questions also need sql_dataset_id (a dataset of the same course).
    """
    assessment = Assessment(
        course_id=course_id,
        created_by=created_by,
        kind=kind,
        title=title,
        difficulty=difficulty,
        topics=topics,
        generated_by_ai=generated_by_ai,
        status="draft",
        topic=topic,
        meta=meta,
    )
    for i, q in enumerate(questions, start=1):
        assessment.questions.append(_question_from_dict(q, position=i))
    if not assessment.questions:
        raise RepositoryError("A draft needs at least one question")
    db.add(assessment)
    db.flush()
    log_action(db, created_by, "assessment.create_draft", "assessment", assessment.id,
               {"kind": kind, "questions": len(assessment.questions)})
    return assessment


_QUESTION_FIELDS = ("qtype", "difficulty", "prompt", "choices", "answer_key", "rubric", "max_score", "sources", "sql_dataset_id")


def _question_from_dict(q: dict[str, Any], position: int) -> Question:
    missing = [k for k in ("qtype", "prompt", "answer_key") if not q.get(k)]
    if missing:
        raise RepositoryError(f"Question {position} is missing: {', '.join(missing)}")
    data = {k: q[k] for k in _QUESTION_FIELDS if k in q and q[k] is not None}
    if "max_score" in data:
        data["max_score"] = Decimal(str(data["max_score"]))
    return Question(position=position, **data)


def get_assessment(db: Session, assessment_id: int, with_questions: bool = True) -> Assessment | None:
    stmt = select(Assessment).where(Assessment.id == assessment_id)
    if with_questions:
        stmt = stmt.options(selectinload(Assessment.questions))
    return db.scalar(stmt)


def list_assessments(db: Session, course_id: int, status: str | None = None) -> Sequence[Assessment]:
    stmt = select(Assessment).where(Assessment.course_id == course_id).order_by(Assessment.created_at.desc())
    if status:
        stmt = stmt.where(Assessment.status == status)
    return db.scalars(stmt).all()


def list_published_for_student(db: Session, course_id: int) -> Sequence[Assessment]:
    """What a student may see. Never returns drafts."""
    return list_assessments(db, course_id, status="published")


def update_draft_questions(db: Session, assessment_id: int, actor_id: int, questions: Iterable[dict[str, Any]]) -> Assessment:
    """Reviewer edits a draft: replaces all its questions (and the title, if given)."""
    a = _get_assessment_or_fail(db, assessment_id)
    if a.status != "draft":
        raise RepositoryError(f"Only drafts can be edited (status is {a.status})")
    a.questions.clear()
    db.flush()
    for i, q in enumerate(questions, start=1):
        a.questions.append(_question_from_dict(q, position=i))
    if not a.questions:
        raise RepositoryError("A draft needs at least one question")
    log_action(db, actor_id, "assessment.edit", "assessment", a.id, {"questions": len(a.questions)})
    return a


def approve_assessment(db: Session, assessment_id: int, actor_id: int) -> Assessment:
    a = _get_assessment_or_fail(db, assessment_id)
    if a.status != "draft":
        raise RepositoryError(f"Only drafts can be approved (status is {a.status})")
    for q in a.questions:  # freeze the expected result of every SQL question
        if q.qtype == "sql":
            dataset = db.get(SqlDataset, q.sql_dataset_id) if q.sql_dataset_id else None
            if dataset is None or dataset.course_id != a.course_id:
                raise RepositoryError(f"Question {q.position}: SQL question needs a dataset of this course")
            try:
                q.sql_expected_rows = run_reference_query(dataset.setup_sql, q.answer_key)
            except RepositoryError as err:
                raise RepositoryError(f"Question {q.position}: model answer does not run on the dataset ({err})") from err
    a.status = "approved"
    a.approved_by = actor_id
    a.approved_at = _utcnow()
    log_action(db, actor_id, "assessment.approve", "assessment", a.id)
    return a


def reject_assessment(db: Session, assessment_id: int, actor_id: int, reason: str | None = None) -> Assessment:
    a = _get_assessment_or_fail(db, assessment_id)
    if a.status not in ("draft", "approved"):
        raise RepositoryError(f"Cannot reject an assessment with status {a.status}")
    a.status = "rejected"
    a.reject_reason = reason
    log_action(db, actor_id, "assessment.reject", "assessment", a.id, {"reason": reason} if reason else None)
    return a


def publish_assessment(db: Session, assessment_id: int, actor_id: int, due_at: datetime | None = None) -> Assessment:
    a = _get_assessment_or_fail(db, assessment_id)
    if a.status != "approved":
        raise RepositoryError("Only approved assessments can be published")
    a.status = "published"
    a.published_at = _utcnow()
    if due_at is not None:
        a.due_at = due_at
    log_action(db, actor_id, "assessment.publish", "assessment", a.id)
    return a


def _get_assessment_or_fail(db: Session, assessment_id: int) -> Assessment:
    a = get_assessment(db, assessment_id)
    if a is None:
        raise RepositoryError(f"Assessment {assessment_id} not found")
    return a


# ---------------------------------------------------------------------------
# Lecture slides
# ---------------------------------------------------------------------------
_SLIDE_FIELDS = ("title", "bullets", "speaker_notes", "sources")


def _slide_from_dict(s: dict[str, Any], number: int) -> Slide:
    if not s.get("title") or not s.get("bullets"):
        raise RepositoryError(f"Slide {number} needs a title and bullets")
    return Slide(number=number, **{k: s[k] for k in _SLIDE_FIELDS if k in s and s[k] is not None})


def save_presentation_draft(
    db: Session,
    course_id: int,
    created_by: int,
    title: str,
    topic: str,
    slides: Iterable[dict[str, Any]],
    generated_by_ai: bool = True,
    meta: dict[str, Any] | None = None,
) -> Presentation:
    """Save an AI slide draft (from Role 6's PresentationDraft). Each slide dict: title, bullets,
    and optionally speaker_notes, sources. Slides are numbered in the order given."""
    p = Presentation(course_id=course_id, created_by=created_by, title=title, topic=topic,
                     generated_by_ai=generated_by_ai, status="draft", meta=meta)
    for i, s in enumerate(slides, start=1):
        p.slides.append(_slide_from_dict(s, i))
    if not p.slides:
        raise RepositoryError("A presentation needs at least one slide")
    db.add(p)
    db.flush()
    log_action(db, created_by, "presentation.create_draft", "presentation", p.id, {"slides": len(p.slides)})
    return p


def get_presentation(db: Session, presentation_id: int) -> Presentation | None:
    return db.scalar(
        select(Presentation).where(Presentation.id == presentation_id).options(selectinload(Presentation.slides))
    )


def list_presentations(db: Session, course_id: int, status: str | None = None) -> Sequence[Presentation]:
    stmt = select(Presentation).where(Presentation.course_id == course_id).order_by(Presentation.created_at.desc())
    if status:
        stmt = stmt.where(Presentation.status == status)
    return db.scalars(stmt).all()


def _get_presentation_or_fail(db: Session, presentation_id: int) -> Presentation:
    p = get_presentation(db, presentation_id)
    if p is None:
        raise RepositoryError(f"Presentation {presentation_id} not found")
    return p


def update_presentation_slides(db: Session, presentation_id: int, actor_id: int, slides: Iterable[dict[str, Any]]) -> Presentation:
    """Reviewer edits a draft: replaces all its slides."""
    p = _get_presentation_or_fail(db, presentation_id)
    if p.status != "draft":
        raise RepositoryError(f"Only drafts can be edited (status is {p.status})")
    p.slides.clear()
    db.flush()
    for i, s in enumerate(slides, start=1):
        p.slides.append(_slide_from_dict(s, i))
    if not p.slides:
        raise RepositoryError("A presentation needs at least one slide")
    log_action(db, actor_id, "presentation.edit", "presentation", p.id, {"slides": len(p.slides)})
    return p


def approve_presentation(db: Session, presentation_id: int, actor_id: int) -> Presentation:
    p = _get_presentation_or_fail(db, presentation_id)
    if p.status != "draft":
        raise RepositoryError(f"Only drafts can be approved (status is {p.status})")
    p.status, p.approved_by, p.approved_at = "approved", actor_id, _utcnow()
    log_action(db, actor_id, "presentation.approve", "presentation", p.id)
    return p


def reject_presentation(db: Session, presentation_id: int, actor_id: int, reason: str | None = None) -> Presentation:
    p = _get_presentation_or_fail(db, presentation_id)
    if p.status != "draft":
        raise RepositoryError(f"Only drafts can be rejected (status is {p.status})")
    p.status = "rejected"
    p.reject_reason = reason
    log_action(db, actor_id, "presentation.reject", "presentation", p.id, {"reason": reason} if reason else None)
    return p


# ---------------------------------------------------------------------------
# Submissions
# ---------------------------------------------------------------------------
def submit_answers(db: Session, assessment_id: int, student_id: int, answers: dict[int, str]) -> Submission:
    """answers = {question_id: answer_text}. One submission per student per assessment."""
    a = _get_assessment_or_fail(db, assessment_id)
    if a.status != "published":
        raise RepositoryError("Students can only submit to published assessments")
    if a.due_at is not None and _utcnow() > _aware(a.due_at):
        raise RepositoryError("The deadline has passed")
    exists = db.scalar(
        select(Submission.id).where(Submission.assessment_id == assessment_id, Submission.student_id == student_id)
    )
    if exists:
        raise RepositoryError("You already submitted this assessment")
    valid_ids = {q.id for q in a.questions}
    unknown = set(answers) - valid_ids
    if unknown:
        raise RepositoryError(f"Unknown question ids: {sorted(unknown)}")

    sub = Submission(assessment_id=assessment_id, student_id=student_id)
    for qid, text in answers.items():
        sub.answers.append(Answer(question_id=qid, answer_text=text))
    db.add(sub)
    db.flush()
    return sub


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def get_submission(db: Session, submission_id: int) -> Submission | None:
    return db.scalar(
        select(Submission)
        .where(Submission.id == submission_id)
        .options(
            selectinload(Submission.answers).selectinload(Answer.proposed_grades),
            selectinload(Submission.answers).selectinload(Answer.approved_grade),
            selectinload(Submission.answers).selectinload(Answer.question),
        )
    )


def list_submissions(db: Session, assessment_id: int) -> Sequence[Submission]:
    return db.scalars(
        select(Submission).where(Submission.assessment_id == assessment_id).order_by(Submission.submitted_at)
    ).all()


# ---------------------------------------------------------------------------
# Grades
# ---------------------------------------------------------------------------
def save_proposed_grade(
    db: Session,
    answer_id: int,
    score: float | Decimal,
    grader: str,
    feedback: str | None = None,
    explanation: str | None = None,
    model_name: str | None = None,
    details: dict[str, Any] | None = None,
) -> ProposedGrade:
    """Store the AI's suggested grade (from Role 7's SuggestedGrade). Not visible to students."""
    answer = db.get(Answer, answer_id)
    if answer is None:
        raise RepositoryError(f"Answer {answer_id} not found")
    score = Decimal(str(score))
    if score < 0 or score > answer.question.max_score:
        raise RepositoryError(f"Score {score} is outside 0..{answer.question.max_score}")
    pg = ProposedGrade(
        answer_id=answer_id, score=score, grader=grader,
        feedback=feedback, explanation=explanation, model_name=model_name, details=details,
    )
    db.add(pg)
    db.flush()
    return pg


def approve_grade(
    db: Session,
    answer_id: int,
    actor_id: int,
    score: float | Decimal | None = None,
    feedback: str | None = None,
) -> ApprovedGrade:
    """Doctor/TA approves a grade. If score is None, the latest proposed grade is accepted as-is.
    Passing a score means the reviewer edited it."""
    answer = db.get(Answer, answer_id)
    if answer is None:
        raise RepositoryError(f"Answer {answer_id} not found")
    latest = answer.proposed_grades[-1] if answer.proposed_grades else None
    if score is None:
        if latest is None:
            raise RepositoryError("No proposed grade to accept; pass a score")
        score, feedback = latest.score, feedback if feedback is not None else latest.feedback
    score = Decimal(str(score))
    if score < 0 or score > answer.question.max_score:
        raise RepositoryError(f"Score {score} is outside 0..{answer.question.max_score}")

    edited = latest is None or score != latest.score
    if answer.approved_grade is None:
        answer.approved_grade = ApprovedGrade(
            score=score, feedback=feedback, approved_by=actor_id,
            proposed_grade_id=latest.id if latest else None,
        )
    else:
        ag = answer.approved_grade
        ag.score, ag.feedback, ag.approved_by, ag.approved_at = score, feedback, actor_id, _utcnow()
        ag.proposed_grade_id = latest.id if latest else None
    db.flush()
    log_action(db, actor_id, "grade.approve", "answer", answer_id, {
        "score": str(score),
        "proposed": str(latest.score) if latest else None,
        "edited": edited,
    })
    _refresh_submission_status(db, answer.submission)
    return answer.approved_grade


def _refresh_submission_status(db: Session, sub: Submission) -> None:
    if sub.status != "released" and all(a.approved_grade is not None for a in sub.answers):
        sub.status = "graded"


def release_results(db: Session, submission_id: int, actor_id: int) -> Submission:
    """Make approved grades visible to the student. Every answer must have an approved grade."""
    sub = get_submission(db, submission_id)
    if sub is None:
        raise RepositoryError(f"Submission {submission_id} not found")
    missing = [a.question_id for a in sub.answers if a.approved_grade is None]
    if missing:
        raise RepositoryError(f"Questions not approved yet: {missing}")
    sub.status = "released"
    sub.released_at = _utcnow()
    log_action(db, actor_id, "grade.release", "submission", sub.id)
    return sub


def get_student_result(db: Session, submission_id: int, student_id: int) -> dict[str, Any] | None:
    """What the student sees. Returns None until results are released. Never includes proposed grades."""
    sub = get_submission(db, submission_id)
    if sub is None or sub.student_id != student_id or sub.status != "released":
        return None
    items = []
    for a in sorted(sub.answers, key=lambda x: x.question.position):
        ag = a.approved_grade
        items.append({
            "question_id": a.question_id,
            "position": a.question.position,
            "max_score": a.question.max_score,
            "score": ag.score if ag else None,
            "feedback": ag.feedback if ag else None,
        })
    return {
        "submission_id": sub.id,
        "total": sum((i["score"] or 0) for i in items),
        "max_total": sum(i["max_score"] for i in items),
        "items": items,
    }


def list_pending_reviews(db: Session, course_id: int) -> dict[str, list]:
    """For the review screen: quiz drafts and slide drafts waiting for approval, and answers with an AI grade but no approved grade."""
    drafts = list(list_assessments(db, course_id, status="draft"))
    answers = db.scalars(
        select(Answer)
        .join(Submission, Submission.id == Answer.submission_id)
        .join(Assessment, Assessment.id == Submission.assessment_id)
        .where(Assessment.course_id == course_id)
        .where(Answer.proposed_grades.any())
        .where(~Answer.approved_grade.has())
        .options(selectinload(Answer.proposed_grades), selectinload(Answer.question))
    ).all()
    presentations = list(list_presentations(db, course_id, status="draft"))
    return {"drafts": drafts, "presentations": presentations, "grades": list(answers)}
