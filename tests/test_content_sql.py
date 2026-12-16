"""SQL questions must run on the course's own tables, not on tables from the books in CONTEXT."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
pytest.importorskip("langchain_core")
pytest.importorskip("pydantic_settings")
from app.agents.content_generation import _sql_error  # noqa: E402

DDL = "CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT, dept TEXT, gpa REAL);"


def test_query_on_course_tables_runs():
    assert _sql_error("SELECT name FROM students WHERE gpa > 3 ORDER BY gpa DESC", DDL) is None


def test_query_on_book_tables_is_refused():
    assert "Employees" in _sql_error("SELECT * FROM Employees", DDL)
    assert "salary" in _sql_error("SELECT salary FROM students", DDL)


def test_no_tables_means_no_check():
    assert _sql_error("SELECT 1", None) is None
