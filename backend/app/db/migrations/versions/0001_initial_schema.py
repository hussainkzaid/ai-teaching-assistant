"""initial schema

Owner: Role 4 - Database / Data

Revision ID: 0001
Revises:
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _now():
    return sa.text("CURRENT_TIMESTAMP")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(50), nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="student"),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("role IN ('doctor', 'ta', 'student')", name="ck_users_role"),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "courses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(30), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.PrimaryKeyConstraint("id", name="pk_courses"),
        sa.UniqueConstraint("code", name="uq_courses_code"),
    )

    op.create_table(
        "course_members",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE",
                  name="fk_course_members_course_id_courses"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE",
                  name="fk_course_members_user_id_users"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.PrimaryKeyConstraint("id", name="pk_course_members"),
        sa.UniqueConstraint("course_id", "user_id", name="uq_course_members_course_user"),
        sa.CheckConstraint("role IN ('doctor', 'ta', 'student')", name="ck_course_members_role"),
    )
    op.create_index("ix_course_members_course_id", "course_members", ["course_id"])
    op.create_index("ix_course_members_user_id", "course_members", ["user_id"])

    op.create_table(
        "course_files",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE",
                  name="fk_course_files_course_id_courses"), nullable=False),
        sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL",
                  name="fk_course_files_uploaded_by_users"), nullable=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("storage_path", sa.String(500), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="uploaded"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("chunks", sa.Integer(), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.PrimaryKeyConstraint("id", name="pk_course_files"),
        sa.CheckConstraint("status IN ('uploaded', 'processing', 'ready', 'failed')", name="ck_course_files_status"),
    )
    op.create_index("ix_course_files_course_id", "course_files", ["course_id"])

    op.create_table(
        "sql_datasets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE",
                  name="fk_sql_datasets_course_id_courses"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("setup_sql", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL",
                  name="fk_sql_datasets_created_by_users"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.PrimaryKeyConstraint("id", name="pk_sql_datasets"),
        sa.UniqueConstraint("course_id", "name", name="uq_sql_datasets_course_name"),
    )
    op.create_index("ix_sql_datasets_course_id", "sql_datasets", ["course_id"])

    op.create_table(
        "assessments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE",
                  name="fk_assessments_course_id_courses"), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL",
                  name="fk_assessments_created_by_users"), nullable=True),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("difficulty", sa.String(10), nullable=False, server_default="mixed"),
        sa.Column("topics", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(15), nullable=False, server_default="draft"),
        sa.Column("generated_by_ai", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL",
                  name="fk_assessments_approved_by_users"), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("topic", sa.String(200), nullable=True),
        sa.Column("reject_reason", sa.Text(), nullable=True),
        sa.Column("meta", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_assessments"),
        sa.CheckConstraint("kind IN ('quiz', 'exam', 'assignment')", name="ck_assessments_kind"),
        sa.CheckConstraint("difficulty IN ('easy', 'medium', 'hard', 'mixed')", name="ck_assessments_difficulty"),
        sa.CheckConstraint("status IN ('draft', 'approved', 'published', 'rejected')", name="ck_assessments_status"),
        sa.CheckConstraint("status <> 'published' OR approved_by IS NOT NULL",
                           name="ck_assessments_published_needs_approval"),
    )
    op.create_index("ix_assessments_course_id", "assessments", ["course_id"])
    op.create_index("ix_assessments_status", "assessments", ["status"])

    op.create_table(
        "questions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("assessments.id", ondelete="CASCADE",
                  name="fk_questions_assessment_id_assessments"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("qtype", sa.String(15), nullable=False),
        sa.Column("difficulty", sa.String(10), nullable=False, server_default="medium"),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("choices", sa.JSON(), nullable=True),
        sa.Column("answer_key", sa.Text(), nullable=False),
        sa.Column("rubric", sa.JSON(), nullable=True),
        sa.Column("max_score", sa.Numeric(6, 2), nullable=False, server_default="1"),
        sa.Column("sources", sa.JSON(), nullable=True),
        sa.Column("sql_dataset_id", sa.Integer(), sa.ForeignKey("sql_datasets.id", ondelete="RESTRICT",
                  name="fk_questions_sql_dataset_id_sql_datasets"), nullable=True),
        sa.Column("sql_expected_rows", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_questions"),
        sa.UniqueConstraint("assessment_id", "position", name="uq_questions_assessment_position"),
        sa.CheckConstraint("qtype IN ('mcq', 'true_false', 'short_answer', 'essay', 'sql')", name="ck_questions_qtype"),
        sa.CheckConstraint("difficulty IN ('easy', 'medium', 'hard', 'mixed')", name="ck_questions_difficulty"),
        sa.CheckConstraint("max_score > 0", name="ck_questions_max_score_positive"),
        sa.CheckConstraint("qtype <> 'sql' OR sql_dataset_id IS NOT NULL", name="ck_questions_sql_needs_dataset"),
    )
    op.create_index("ix_questions_assessment_id", "questions", ["assessment_id"])
    op.create_index("ix_questions_sql_dataset_id", "questions", ["sql_dataset_id"])

    op.create_table(
        "submissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("assessments.id", ondelete="CASCADE",
                  name="fk_submissions_assessment_id_assessments"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE",
                  name="fk_submissions_student_id_users"), nullable=False),
        sa.Column("status", sa.String(15), nullable=False, server_default="submitted"),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_submissions"),
        sa.UniqueConstraint("assessment_id", "student_id", name="uq_submissions_assessment_student"),
        sa.CheckConstraint("status IN ('submitted', 'graded', 'released')", name="ck_submissions_status"),
    )
    op.create_index("ix_submissions_assessment_id", "submissions", ["assessment_id"])
    op.create_index("ix_submissions_student_id", "submissions", ["student_id"])

    op.create_table(
        "answers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("submission_id", sa.Integer(), sa.ForeignKey("submissions.id", ondelete="CASCADE",
                  name="fk_answers_submission_id_submissions"), nullable=False),
        sa.Column("question_id", sa.Integer(), sa.ForeignKey("questions.id", ondelete="CASCADE",
                  name="fk_answers_question_id_questions"), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_answers"),
        sa.UniqueConstraint("submission_id", "question_id", name="uq_answers_submission_question"),
    )
    op.create_index("ix_answers_submission_id", "answers", ["submission_id"])
    op.create_index("ix_answers_question_id", "answers", ["question_id"])

    op.create_table(
        "proposed_grades",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("answer_id", sa.Integer(), sa.ForeignKey("answers.id", ondelete="CASCADE",
                  name="fk_proposed_grades_answer_id_answers"), nullable=False),
        sa.Column("score", sa.Numeric(6, 2), nullable=False),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("grader", sa.String(10), nullable=False),
        sa.Column("model_name", sa.String(100), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.PrimaryKeyConstraint("id", name="pk_proposed_grades"),
        sa.CheckConstraint("grader IN ('ai_text', 'ai_sql')", name="ck_proposed_grades_grader"),
        sa.CheckConstraint("score >= 0", name="ck_proposed_grades_score_non_negative"),
    )
    op.create_index("ix_proposed_grades_answer_id", "proposed_grades", ["answer_id"])

    op.create_table(
        "approved_grades",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("answer_id", sa.Integer(), sa.ForeignKey("answers.id", ondelete="CASCADE",
                  name="fk_approved_grades_answer_id_answers"), nullable=False),
        sa.Column("proposed_grade_id", sa.Integer(), sa.ForeignKey("proposed_grades.id", ondelete="SET NULL",
                  name="fk_approved_grades_proposed_grade_id_proposed_grades"), nullable=True),
        sa.Column("score", sa.Numeric(6, 2), nullable=False),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT",
                  name="fk_approved_grades_approved_by_users"), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.PrimaryKeyConstraint("id", name="pk_approved_grades"),
        sa.UniqueConstraint("answer_id", name="uq_approved_grades_answer_id"),
        sa.CheckConstraint("score >= 0", name="ck_approved_grades_score_non_negative"),
    )

    op.create_table(
        "presentations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE",
                  name="fk_presentations_course_id_courses"), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL",
                  name="fk_presentations_created_by_users"), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("topic", sa.String(200), nullable=False),
        sa.Column("status", sa.String(15), nullable=False, server_default="draft"),
        sa.Column("generated_by_ai", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL",
                  name="fk_presentations_approved_by_users"), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reject_reason", sa.Text(), nullable=True),
        sa.Column("meta", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_presentations"),
        sa.CheckConstraint("status IN ('draft', 'approved', 'rejected')", name="ck_presentations_status"),
        sa.CheckConstraint("status <> 'approved' OR approved_by IS NOT NULL",
                           name="ck_presentations_approved_needs_approver"),
    )
    op.create_index("ix_presentations_course_id", "presentations", ["course_id"])
    op.create_index("ix_presentations_status", "presentations", ["status"])

    op.create_table(
        "slides",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("presentation_id", sa.Integer(), sa.ForeignKey("presentations.id", ondelete="CASCADE",
                  name="fk_slides_presentation_id_presentations"), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("bullets", sa.JSON(), nullable=False),
        sa.Column("speaker_notes", sa.Text(), nullable=True),
        sa.Column("sources", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_slides"),
        sa.UniqueConstraint("presentation_id", "number", name="uq_slides_presentation_number"),
        sa.CheckConstraint("number >= 1", name="ck_slides_number_positive"),
    )
    op.create_index("ix_slides_presentation_id", "slides", ["presentation_id"])

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL",
                  name="fk_audit_log_actor_id_users"), nullable=True),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=_now()),
        sa.PrimaryKeyConstraint("id", name="pk_audit_log"),
    )
    op.create_index("ix_audit_log_actor_id", "audit_log", ["actor_id"])
    op.create_index("ix_audit_log_created_at", "audit_log", ["created_at"])


def downgrade() -> None:
    for table in (
        "audit_log",
        "approved_grades",
        "proposed_grades",
        "slides",
        "presentations",
        "answers",
        "submissions",
        "questions",
        "sql_datasets",
        "assessments",
        "course_files",
        "course_members",
        "courses",
        "users",
    ):
        op.drop_table(table)
