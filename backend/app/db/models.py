"""Database models

Owner: Role 4 - Database / Data
Does: All PostgreSQL tables.

Rules this schema enforces:
- A user's role is per course (the same person can be a TA in one course and a student in another).
- AI output is always stored as a draft first. Content becomes visible to students only when
  status = "published", and only after a doctor or TA approved it.
- Suggested grades (from AI) and approved grades (from a human) live in separate tables.
  A student only ever sees approved grades.
- Every approval, edit, rejection, publish and release is written to audit_log.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

# ---------------------------------------------------------------------------
# Allowed values (kept as plain strings + CHECK constraints, so they are easy
# to read in SQL and simple to change in a migration).
# ---------------------------------------------------------------------------
MEMBER_ROLES = ("doctor", "ta", "student")
FILE_STATUSES = ("uploaded", "processing", "ready", "failed")
ASSESSMENT_KINDS = ("quiz", "exam", "assignment")  # same names as Role 6 schemas
DIFFICULTIES = ("easy", "medium", "hard", "mixed")
ASSESSMENT_STATUSES = ("draft", "approved", "published", "rejected")
QUESTION_TYPES = ("mcq", "true_false", "short_answer", "essay", "sql")
SUBMISSION_STATUSES = ("submitted", "graded", "released")
PRESENTATION_STATUSES = ("draft", "approved", "rejected")
GRADER_KINDS = ("ai_text", "ai_sql")


def _in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({quoted})"


def _now() -> Any:
    return func.now()


# ---------------------------------------------------------------------------
# Users and courses
# ---------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in("role", MEMBER_ROLES), name="role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)  # used to log in
    full_name: Mapped[str] = mapped_column(String(120))
    # Account type chosen at signup (doctor / TA need an invite code). Which courses a user is in,
    # and their role inside each one, is in course_members.
    role: Mapped[str] = mapped_column(String(20), default="student", server_default="student")
    email: Mapped[str | None] = mapped_column(String(255), unique=True)
    phone: Mapped[str | None] = mapped_column(String(20))  # asked at sign-up by the Backend (Role 3)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    memberships: Mapped[list[CourseMember]] = relationship(back_populates="user")


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    members: Mapped[list[CourseMember]] = relationship(back_populates="course", cascade="all, delete-orphan")
    files: Mapped[list[CourseFile]] = relationship(back_populates="course", cascade="all, delete-orphan")
    assessments: Mapped[list[Assessment]] = relationship(back_populates="course", cascade="all, delete-orphan")
    presentations: Mapped[list[Presentation]] = relationship(back_populates="course", cascade="all, delete-orphan")
    sql_datasets: Mapped[list[SqlDataset]] = relationship(back_populates="course", cascade="all, delete-orphan")


class CourseMember(Base):
    __tablename__ = "course_members"
    __table_args__ = (
        UniqueConstraint("course_id", "user_id", name="uq_course_members_course_user"),
        CheckConstraint(_in("role", MEMBER_ROLES), name="role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    course: Mapped[Course] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="memberships")


# ---------------------------------------------------------------------------
# Course material
# ---------------------------------------------------------------------------
class CourseFile(Base):
    __tablename__ = "course_files"
    __table_args__ = (CheckConstraint(_in("status", FILE_STATUSES), name="status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(500))
    mime_type: Mapped[str | None] = mapped_column(String(100))
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="uploaded", server_default="uploaded")
    error: Mapped[str | None] = mapped_column(Text)  # filled by RAG ingest (Role 5) if processing fails
    chunks: Mapped[int | None] = mapped_column(Integer)  # how many chunks ingestion stored
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    course: Mapped[Course] = relationship(back_populates="files")


# ---------------------------------------------------------------------------
# SQL datasets (tables + data that SQL questions run on)
# ---------------------------------------------------------------------------
class SqlDataset(Base):
    """A small database written once per course by the doctor or TA (CREATE TABLE + INSERT).
    Every SQL question in the course points to one of these. The grader (Role 7) runs the
    student's query on it and compares with Question.sql_expected_rows."""

    __tablename__ = "sql_datasets"
    __table_args__ = (UniqueConstraint("course_id", "name", name="uq_sql_datasets_course_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    setup_sql: Mapped[str] = mapped_column(Text)  # CREATE TABLE ... ; INSERT INTO ... ;
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    course: Mapped[Course] = relationship(back_populates="sql_datasets")


# ---------------------------------------------------------------------------
# Quizzes / exams / tasks
# ---------------------------------------------------------------------------
class Assessment(Base):
    """A quiz, exam or task. Starts as an AI draft and must be approved before publishing."""

    __tablename__ = "assessments"
    __table_args__ = (
        CheckConstraint(_in("kind", ASSESSMENT_KINDS), name="kind"),
        CheckConstraint(_in("difficulty", DIFFICULTIES), name="difficulty"),
        CheckConstraint(_in("status", ASSESSMENT_STATUSES), name="status"),
        # Published content must have been approved by someone.
        CheckConstraint("status <> 'published' OR approved_by IS NOT NULL", name="published_needs_approval"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(200))
    difficulty: Mapped[str] = mapped_column(String(10), default="mixed", server_default="mixed")
    topics: Mapped[list[str] | None] = mapped_column(JSON)  # chapters / topics requested
    status: Mapped[str] = mapped_column(String(15), default="draft", server_default="draft", index=True)
    generated_by_ai: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    topic: Mapped[str | None] = mapped_column(String(200))
    reject_reason: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict | None] = mapped_column(JSON)  # generation details kept for the reviewer: warnings, request

    course: Mapped[Course] = relationship(back_populates="assessments")
    questions: Mapped[list[Question]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan", order_by="Question.position"
    )
    submissions: Mapped[list[Submission]] = relationship(back_populates="assessment", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("assessment_id", "position", name="uq_questions_assessment_position"),
        CheckConstraint(_in("qtype", QUESTION_TYPES), name="qtype"),
        CheckConstraint(_in("difficulty", DIFFICULTIES), name="difficulty"),
        CheckConstraint("max_score > 0", name="max_score_positive"),
        CheckConstraint("qtype <> 'sql' OR sql_dataset_id IS NOT NULL", name="sql_needs_dataset"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    qtype: Mapped[str] = mapped_column(String(15))
    difficulty: Mapped[str] = mapped_column(String(10), default="medium", server_default="medium")
    prompt: Mapped[str] = mapped_column(Text)
    choices: Mapped[list[str] | None] = mapped_column(JSON)  # mcq only
    answer_key: Mapped[str] = mapped_column(Text)  # model answer, or reference SQL for qtype="sql"
    rubric: Mapped[list[dict] | None] = mapped_column(JSON)  # [{"criterion": "...", "points": 2}, ...]
    max_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=1, server_default="1")
    sources: Mapped[list[dict] | None] = mapped_column(JSON)  # [{"file_id": 3, "page": 12}, ...]
    # SQL questions only: the course dataset the query runs on, and the result of answer_key on it.
    # sql_expected_rows is filled automatically when the assessment is approved (see repository.approve_assessment).
    sql_dataset_id: Mapped[int | None] = mapped_column(ForeignKey("sql_datasets.id", ondelete="RESTRICT"), index=True)
    sql_expected_rows: Mapped[list[list] | None] = mapped_column(JSON)

    assessment: Mapped[Assessment] = relationship(back_populates="questions")


# ---------------------------------------------------------------------------
# Student answers and grades
# ---------------------------------------------------------------------------
class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("assessment_id", "student_id", name="uq_submissions_assessment_student"),
        CheckConstraint(_in("status", SUBMISSION_STATUSES), name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(15), default="submitted", server_default="submitted")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    assessment: Mapped[Assessment] = relationship(back_populates="submissions")
    answers: Mapped[list[Answer]] = relationship(back_populates="submission", cascade="all, delete-orphan")


class Answer(Base):
    __tablename__ = "answers"
    __table_args__ = (UniqueConstraint("submission_id", "question_id", name="uq_answers_submission_question"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"), index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), index=True)
    answer_text: Mapped[str] = mapped_column(Text)

    submission: Mapped[Submission] = relationship(back_populates="answers")
    question: Mapped[Question] = relationship()
    proposed_grades: Mapped[list[ProposedGrade]] = relationship(
        back_populates="answer", cascade="all, delete-orphan", order_by="ProposedGrade.id"
    )
    approved_grade: Mapped[ApprovedGrade | None] = relationship(
        back_populates="answer", cascade="all, delete-orphan", uselist=False
    )


class ProposedGrade(Base):
    """Suggested by AI (Role 7). Never shown to the student."""

    __tablename__ = "proposed_grades"
    __table_args__ = (
        CheckConstraint(_in("grader", GRADER_KINDS), name="grader"),
        CheckConstraint("score >= 0", name="score_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("answers.id", ondelete="CASCADE"), index=True)
    score: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    feedback: Mapped[str | None] = mapped_column(Text)  # for the student, if approved as-is
    explanation: Mapped[str | None] = mapped_column(Text)  # for the reviewer: why this score
    grader: Mapped[str] = mapped_column(String(10))
    model_name: Mapped[str | None] = mapped_column(String(100))
    details: Mapped[dict | None] = mapped_column(JSON)  # per-criterion / per-test-case breakdown for the reviewer
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    answer: Mapped[Answer] = relationship(back_populates="proposed_grades")


class ApprovedGrade(Base):
    """Set by a doctor or TA. This is the only grade a student can see (after release)."""

    __tablename__ = "approved_grades"
    __table_args__ = (CheckConstraint("score >= 0", name="score_non_negative"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("answers.id", ondelete="CASCADE"), unique=True)
    proposed_grade_id: Mapped[int | None] = mapped_column(ForeignKey("proposed_grades.id", ondelete="SET NULL"))
    score: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    feedback: Mapped[str | None] = mapped_column(Text)
    approved_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())

    answer: Mapped[Answer] = relationship(back_populates="approved_grade")


# ---------------------------------------------------------------------------
# Lecture slides (presentation drafts for the doctor)
# ---------------------------------------------------------------------------
class Presentation(Base):
    """AI-generated lecture slides. Stays a draft until a doctor or TA approves it;
    approved slides are shown to the course's students."""

    __tablename__ = "presentations"
    __table_args__ = (
        CheckConstraint(_in("status", PRESENTATION_STATUSES), name="status"),
        CheckConstraint("status <> 'approved' OR approved_by IS NOT NULL", name="approved_needs_approver"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200))
    topic: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(15), default="draft", server_default="draft", index=True)
    generated_by_ai: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reject_reason: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict | None] = mapped_column(JSON)  # warnings, request

    course: Mapped[Course] = relationship(back_populates="presentations")
    slides: Mapped[list[Slide]] = relationship(
        back_populates="presentation", cascade="all, delete-orphan", order_by="Slide.number"
    )


class Slide(Base):
    __tablename__ = "slides"
    __table_args__ = (
        UniqueConstraint("presentation_id", "number", name="uq_slides_presentation_number"),
        CheckConstraint("number >= 1", name="number_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    presentation_id: Mapped[int] = mapped_column(ForeignKey("presentations.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    bullets: Mapped[list[str]] = mapped_column(JSON)
    speaker_notes: Mapped[str | None] = mapped_column(Text)
    sources: Mapped[list[dict] | None] = mapped_column(JSON)  # [{"file_id": 3, "page": 12}, ...]

    presentation: Mapped[Presentation] = relationship(back_populates="slides")


# ---------------------------------------------------------------------------
# Revoked refresh tokens (log out)
# ---------------------------------------------------------------------------
class RevokedToken(Base):
    """A refresh token that was logged out. Rows can be deleted after expires_at."""

    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now())


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------
class AuditLog(Base):
    """Who did what, and when. Rows are only ever inserted, never updated or deleted."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(50))  # e.g. "assessment.approve", "grade.approve"
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[int] = mapped_column(Integer)
    details: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_now(), index=True)
