"""Seed data

Owner: Role 4 - Database / Data
Does: Create a sample course, users, and data for the demo.

Run from the repo root, after `alembic upgrade head`:

    python scripts/seed_data.py

Safe to run twice: it skips anything that already exists.
All accounts share one dev password, read from SEED_PASSWORD (default below). Never use it outside local dev.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from sqlalchemy import select  # noqa: E402

from app.db import repository as repo  # noqa: E402
from app.db.models import Course  # noqa: E402
from app.db.session import get_sessionmaker  # noqa: E402

SEED_PASSWORD = os.getenv("SEED_PASSWORD", "ChangeMe123!")

USERS = [
    ("Dr. Sara Ahmed", "doctor@demo.local", "doctor"),
    ("Omar Hassan (TA)", "ta@demo.local", "ta"),
    ("Student One", "student1@demo.local", "student"),
    ("Student Two", "student2@demo.local", "student"),
]

COURSE = ("DB101", "Introduction to Databases")

DEMO_QUIZ = [
    {
        "qtype": "mcq",
        "difficulty": "easy",
        "prompt": "Which SQL clause filters rows before grouping?",
        "choices": ["WHERE", "HAVING", "ORDER BY", "GROUP BY"],
        "answer_key": "WHERE",
        "max_score": 1,
        "sources": [{"file": "lecture_03.pdf", "page": 7}],
    },
    {
        "qtype": "short_answer",
        "difficulty": "medium",
        "prompt": "Explain the difference between a primary key and a foreign key.",
        "answer_key": "A primary key uniquely identifies each row in its table. "
                      "A foreign key references a primary key in another table to link the two.",
        "rubric": [
            {"criterion": "Primary key uniquely identifies a row", "points": 2},
            {"criterion": "Foreign key references another table's key", "points": 2},
        ],
        "max_score": 4,
        "sources": [{"file": "lecture_02.pdf", "page": 12}],
    },
    {
        "qtype": "sql",
        "difficulty": "medium",
        "prompt": "List the names of students with a GPA above 3.0, ordered by name.",
        "answer_key": "SELECT name FROM students WHERE gpa > 3.0 ORDER BY name;",
        "sql_schema": (
            "CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT, gpa REAL);\n"
            "INSERT INTO students VALUES (1,'Ali',3.4),(2,'Mona',2.8),(3,'Youssef',3.9);"
        ),
        "max_score": 3,
    },
]


def hash_password(password: str) -> str:
    """Use the real hasher from Role 3 when it exists, so seeded users can log in."""
    try:
        from app.core.security import hash_password as real_hash

        return real_hash(password)
    except (ImportError, AttributeError):
        salt = secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 390_000).hex()
        print("! app.core.security.hash_password not ready yet; using a temporary pbkdf2 hash. "
              "Re-run the seed after Role 3 implements it.")
        return f"pbkdf2_sha256$390000${salt}${digest}"


def main() -> None:
    SessionLocal = get_sessionmaker()
    with SessionLocal() as db:
        users = {}
        for full_name, email, role in USERS:
            user = repo.get_user_by_email(db, email) or repo.create_user(db, full_name, email, hash_password(SEED_PASSWORD))
            users[role if role != "student" else email] = user

        course = db.scalar(select(Course).where(Course.code == COURSE[0])) or repo.create_course(db, *COURSE)
        for full_name, email, role in USERS:
            repo.add_member(db, course.id, repo.get_user_by_email(db, email).id, role)

        if not repo.list_assessments(db, course.id):
            doctor = users["doctor"]
            draft = repo.save_draft(
                db, course.id, doctor.id, kind="quiz", title="Quiz 1: SQL Basics",
                questions=DEMO_QUIZ, difficulty="mixed", topics=["SQL basics", "Keys"],
            )
            print(f"Created draft quiz #{draft.id} (status: draft, waiting for review)")

        db.commit()
        print(f"Seeded course {course.code} with {len(USERS)} users. Password for all: SEED_PASSWORD")


if __name__ == "__main__":
    main()
