"""Database tests

Owner: Role 4 - Database / Data
Run from the repo root:  pytest tests/test_db.py -q
Uses an in-memory SQLite database, so no PostgreSQL is needed.
"""

import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

pytest.importorskip("sqlalchemy")  # skipped (not failed) where the database packages are not installed

from sqlalchemy.exc import IntegrityError  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.db import models  # noqa: E402,F401
from app.db import repository as repo  # noqa: E402
from app.db.session import Base, make_engine  # noqa: E402

QUESTIONS = [
    {"qtype": "mcq", "prompt": "Pick WHERE", "choices": ["WHERE", "HAVING"], "answer_key": "WHERE", "max_score": 1},
    {"qtype": "short_answer", "prompt": "Explain PK", "answer_key": "Unique row id", "max_score": 4,
     "rubric": [{"criterion": "unique", "points": 4}]},
]


@pytest.fixture()
def db():
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def world(db):
    doctor = repo.create_user(db, "doc", "Doc", "h", role="doctor")
    ta = repo.create_user(db, "ta", "TA", "h", role="ta")
    student = repo.create_user(db, "stu", "Stu", "h")
    course = repo.create_course(db, "db101", "Databases")
    repo.add_member(db, course.id, doctor.id, "doctor")
    repo.add_member(db, course.id, ta.id, "ta")
    repo.add_member(db, course.id, student.id, "student")
    db.flush()
    return {"doctor": doctor, "ta": ta, "student": student, "course": course}


def test_roles_are_per_course(db, world):
    c, s = world["course"], world["student"]
    assert repo.get_member_role(db, c.id, s.id) == "student"
    other = repo.create_course(db, "AI200", "AI")
    assert repo.get_member_role(db, other.id, s.id) is None
    repo.add_member(db, other.id, s.id, "ta")
    assert {role for _, role in repo.list_user_courses(db, s.id)} == {"student", "ta"}


def test_duplicate_username_rejected(db, world):
    with pytest.raises(repo.RepositoryError):
        repo.create_user(db, "DOC", "Again", "h")
    assert repo.get_user_by_username(db, " Doc ").full_name == "Doc"


def test_invalid_role_rejected_by_db(db, world):
    db.add(models.CourseMember(course_id=world["course"].id, user_id=world["doctor"].id, role="admin"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_reject_keeps_reason(db, world):
    a = repo.save_draft(db, world["course"].id, world["doctor"].id, "assignment", "A1", QUESTIONS,
                        topic="Keys", meta={"warnings": ["check Q2"]})
    repo.reject_assessment(db, a.id, world["ta"].id, "too easy")
    assert a.status == "rejected" and a.reject_reason == "too easy" and a.meta["warnings"] == ["check Q2"]


def test_draft_must_be_approved_before_publish(db, world):
    c, d = world["course"], world["doctor"]
    a = repo.save_draft(db, c.id, d.id, "quiz", "Q1", QUESTIONS)
    assert a.status == "draft" and [q.position for q in a.questions] == [1, 2]
    assert repo.list_published_for_student(db, c.id) == []
    with pytest.raises(repo.RepositoryError):
        repo.publish_assessment(db, a.id, d.id)
    repo.approve_assessment(db, a.id, d.id)
    repo.publish_assessment(db, a.id, d.id)
    assert [x.id for x in repo.list_published_for_student(db, c.id)] == [a.id]


def test_db_blocks_published_without_approver(db, world):
    a = repo.save_draft(db, world["course"].id, world["doctor"].id, "quiz", "Q1", QUESTIONS)
    a.status = "published"
    with pytest.raises(IntegrityError):
        db.flush()


def test_edit_draft_replaces_questions(db, world):
    a = repo.save_draft(db, world["course"].id, world["doctor"].id, "quiz", "Q1", QUESTIONS)
    repo.update_draft_questions(db, a.id, world["ta"].id, QUESTIONS[:1])
    db.flush()
    db.refresh(a)
    assert len(a.questions) == 1


def _published(db, world):
    a = repo.save_draft(db, world["course"].id, world["doctor"].id, "quiz", "Q1", QUESTIONS)
    repo.approve_assessment(db, a.id, world["doctor"].id)
    repo.publish_assessment(db, a.id, world["doctor"].id)
    return a


def test_full_grading_flow(db, world):
    a = _published(db, world)
    q1, q2 = a.questions
    sub = repo.submit_answers(db, a.id, world["student"].id, {q1.id: "WHERE", q2.id: "It is unique"})
    with pytest.raises(repo.RepositoryError):
        repo.submit_answers(db, a.id, world["student"].id, {q1.id: "again"})

    ans1, ans2 = sorted(sub.answers, key=lambda x: x.question_id)
    repo.save_proposed_grade(db, ans1.id, 1, "ai_text", feedback="Correct")
    repo.save_proposed_grade(db, ans2.id, 3, "ai_text", feedback="Missing detail", explanation="1 point off")
    with pytest.raises(repo.RepositoryError):
        repo.save_proposed_grade(db, ans2.id, 9, "ai_text")  # above max_score

    pending = repo.list_pending_reviews(db, world["course"].id)
    assert len(pending["grades"]) == 2

    # Nothing visible to the student before release.
    assert repo.get_student_result(db, sub.id, world["student"].id) is None
    with pytest.raises(repo.RepositoryError):
        repo.release_results(db, sub.id, world["ta"].id)

    repo.approve_grade(db, ans1.id, world["ta"].id)               # accept as-is
    repo.approve_grade(db, ans2.id, world["ta"].id, score=3.5)    # reviewer edits
    db.flush()
    db.refresh(sub)
    assert sub.status == "graded"

    repo.release_results(db, sub.id, world["ta"].id)
    result = repo.get_student_result(db, sub.id, world["student"].id)
    assert result["total"] == Decimal("4.5") and result["max_total"] == Decimal("5")
    assert repo.get_student_result(db, sub.id, world["doctor"].id) is None  # not their submission

    actions = [e.action for e in repo.list_audit(db, limit=50)]
    for expected in ("assessment.approve", "assessment.publish", "grade.approve", "grade.release"):
        assert expected in actions
    edited = [e for e in repo.list_audit(db, entity_type="answer", entity_id=ans2.id)][0]
    assert edited.details["edited"] is True


def test_cannot_submit_to_draft(db, world):
    a = repo.save_draft(db, world["course"].id, world["doctor"].id, "quiz", "Q1", QUESTIONS)
    with pytest.raises(repo.RepositoryError):
        repo.submit_answers(db, a.id, world["student"].id, {a.questions[0].id: "x"})


SLIDES = [
    {"title": "What is a key?", "bullets": ["Primary key", "Foreign key"], "speaker_notes": "Intro", "sources": [{"file": "l1.pdf", "page": 3}]},
    {"title": "Example", "bullets": ["users", "courses"]},
]


def test_presentation_draft_review_flow(db, world):
    c, d, ta = world["course"], world["doctor"], world["ta"]
    p = repo.save_presentation_draft(db, c.id, d.id, "Keys", "Primary and foreign keys", SLIDES)
    assert p.status == "draft" and [s.number for s in p.slides] == [1, 2]
    repo.update_presentation_slides(db, p.id, ta.id, SLIDES[:1])
    db.flush()
    db.refresh(p)
    assert len(p.slides) == 1
    assert [x.id for x in repo.list_pending_reviews(db, c.id)["presentations"]] == [p.id]
    repo.approve_presentation(db, p.id, d.id)
    with pytest.raises(repo.RepositoryError):
        repo.update_presentation_slides(db, p.id, ta.id, SLIDES)
    db.flush()
    assert repo.list_pending_reviews(db, c.id)["presentations"] == []


def test_db_blocks_approved_presentation_without_approver(db, world):
    p = repo.save_presentation_draft(db, world["course"].id, world["doctor"].id, "Keys", "Keys", SLIDES)
    p.status = "approved"
    with pytest.raises(IntegrityError):
        db.flush()


DATASET_SQL = """
CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT, gpa REAL);
INSERT INTO students VALUES (1, 'Ali', 3.4), (2, 'Mona', 2.8), (3, 'Youssef', 3.9);
"""


def _sql_question(dataset_id, answer="SELECT name FROM students WHERE gpa > 3 ORDER BY name"):
    return {"qtype": "sql", "prompt": "Students above 3", "answer_key": answer, "max_score": 3, "sql_dataset_id": dataset_id}


def test_dataset_must_run(db, world):
    with pytest.raises(repo.RepositoryError):
        repo.create_sql_dataset(db, world["course"].id, world["doctor"].id, "Broken", "CREATE TABL oops;")
    ds = repo.create_sql_dataset(db, world["course"].id, world["doctor"].id, "University", DATASET_SQL)
    ddl = repo.get_sql_schema_ddl(ds)
    assert "CREATE TABLE students" in ddl and "INSERT" not in ddl


def test_approve_freezes_expected_rows(db, world):
    c, d = world["course"], world["doctor"]
    ds = repo.create_sql_dataset(db, c.id, d.id, "University", DATASET_SQL)
    a = repo.save_draft(db, c.id, d.id, "quiz", "SQL", [_sql_question(ds.id)])
    assert a.questions[0].sql_expected_rows is None
    repo.approve_assessment(db, a.id, d.id)
    q = a.questions[0]
    assert q.sql_expected_rows == [["Ali"], ["Youssef"]]
    case = repo.get_sql_test_case(db, q.id)
    assert case["expected_rows"] == [["Ali"], ["Youssef"]] and case["ordered"] is True
    assert "CREATE TABLE students" in case["setup_sql"]


def test_approve_refuses_broken_model_answer(db, world):
    c, d = world["course"], world["doctor"]
    ds = repo.create_sql_dataset(db, c.id, d.id, "University", DATASET_SQL)
    a = repo.save_draft(db, c.id, d.id, "quiz", "SQL", [_sql_question(ds.id, "SELECT nam FROM students")])
    with pytest.raises(repo.RepositoryError):
        repo.approve_assessment(db, a.id, d.id)
    assert a.status == "draft"


def test_db_requires_dataset_for_sql_question(db, world):
    with pytest.raises(IntegrityError):
        repo.save_draft(db, world["course"].id, world["doctor"].id, "quiz", "SQL", [_sql_question(None)])


def test_revoked_token_table(db):
    from datetime import datetime, timedelta, timezone

    from app.db.models import RevokedToken

    db.add(RevokedToken(jti="abc", expires_at=datetime.now(timezone.utc) + timedelta(days=1)))
    db.flush()
    assert db.get(RevokedToken, "abc") is not None
