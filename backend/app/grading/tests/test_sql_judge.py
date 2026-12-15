"""Tests for SQL grading behavior and its SQLite execution boundary."""

from __future__ import annotations

from dataclasses import dataclass
import unittest

from app.grading import (
    FixtureConfigurationError,
    SQLJudge,
    SQLTestCase,
    SQLiteRow,
)


@dataclass(frozen=True)
class FakeGradingKey:
    question_id: str
    question_type: str
    max_points: float
    sql_setup: str | None = None


def make_case(
    *,
    expected_rows: tuple[SQLiteRow, ...] = (("CS", 2), ("IS", 1)),
    ordered: bool = False,
    weight: float = 1.0,
) -> SQLTestCase:
    return SQLTestCase(
        name="department_counts",
        setup_sql="""
            CREATE TABLE students (
                student_id INTEGER PRIMARY KEY,
                department TEXT NOT NULL
            );
            INSERT INTO students (student_id, department) VALUES
                (1, 'CS'), (2, 'CS'), (3, 'IS');
        """,
        expected_rows=expected_rows,
        ordered=ordered,
        weight=weight,
    )


class SQLJudgeTests(unittest.TestCase):
    def test_correct_query_passes_without_requiring_row_order(self) -> None:
        result = SQLJudge((make_case(),)).grade(
            "SELECT department, COUNT(*) FROM students GROUP BY department"
        )
        self.assertEqual(result.score_percent, 100.0)
        self.assertTrue(result.case_results[0].passed)
        self.assertTrue(result.requires_human_review)

    def test_grade_key_maps_partial_score_to_question_points(self) -> None:
        key = FakeGradingKey(
            question_id="sql-question-1",
            question_type="sql",
            max_points=4.0,
            sql_setup="Generated setup must not be executed.",
        )
        judge = SQLJudge(
            (make_case(weight=3.0), make_case(expected_rows=(("CS", 99),), weight=1.0))
        )
        result = judge.grade_for_question(
            key,
            "SELECT department, COUNT(*) FROM students GROUP BY department",
        )
        self.assertEqual(result.question_id, "sql-question-1")
        self.assertEqual(result.grade.score_percent, 75.0)
        self.assertEqual(result.points_awarded, 3.0)

    def test_non_sql_grading_key_is_rejected(self) -> None:
        key = FakeGradingKey("q1", "mcq", 2.0)
        with self.assertRaisesRegex(ValueError, "only grade a SQL question"):
            SQLJudge((make_case(),)).grade_for_question(key, "SELECT 1")

    def test_invalid_point_scales_are_rejected(self) -> None:
        for maximum in (0.0, float("inf"), float("nan")):
            with self.subTest(maximum=maximum):
                key = FakeGradingKey("q1", "sql", maximum)
                with self.assertRaisesRegex(ValueError, "positive finite"):
                    SQLJudge((make_case(),)).grade_for_question(key, "SELECT 1")

    def test_ordered_case_checks_row_order(self) -> None:
        case = make_case(ordered=True)
        result = SQLJudge((case,)).grade(
            "SELECT department, COUNT(*) FROM students "
            "GROUP BY department ORDER BY department DESC"
        )
        self.assertEqual(result.score_percent, 0.0)
        self.assertEqual(result.case_results[0].status, "incorrect")

    def test_weighted_cases_produce_partial_score(self) -> None:
        cases = (make_case(weight=3.0), make_case(expected_rows=(("CS", 99),)))
        result = SQLJudge(cases).grade(
            "SELECT department, COUNT(*) FROM students GROUP BY department"
        )
        self.assertEqual(result.score_percent, 75.0)
        self.assertEqual(result.passed_cases, 1)
        self.assertEqual(result.total_cases, 2)

    def test_write_and_metadata_operations_are_blocked(self) -> None:
        for query in (
            "DROP TABLE students",
            "DELETE FROM students",
            "PRAGMA table_info(students)",
            "ATTACH DATABASE ':memory:' AS other",
            "SELECT load_extension('not-allowed')",
        ):
            with self.subTest(query=query):
                result = SQLJudge((make_case(),)).grade(query)
                self.assertEqual(result.case_results[0].status, "blocked")

    def test_common_string_and_pattern_functions_are_allowed(self) -> None:
        for query in (
            "SELECT department, COUNT(*) FROM students WHERE department LIKE '%S' GROUP BY department",
            "SELECT department, COUNT(*) FROM students WHERE department GLOB '?S' GROUP BY department",
            "SELECT rtrim(ltrim(department)), COUNT(*) FROM students GROUP BY department",
            "SELECT printf('%s', department), COUNT(*) FROM students GROUP BY department",
            "SELECT iif(department = 'CS', 'CS', 'IS'), COUNT(*) FROM students GROUP BY department",
        ):
            with self.subTest(query=query):
                result = SQLJudge((make_case(),)).grade(query)
                self.assertEqual(result.score_percent, 100.0)

    def test_group_concat_is_allowed(self) -> None:
        case = make_case(expected_rows=(("CS,CS,IS",),), ordered=True)
        result = SQLJudge((case,)).grade(
            "SELECT group_concat(department) FROM (SELECT department FROM students ORDER BY student_id)"
        )
        self.assertEqual(result.score_percent, 100.0)

    def test_multiple_statements_cannot_run(self) -> None:
        result = SQLJudge((make_case(),)).grade(
            "SELECT department FROM students; DROP TABLE students;"
        )
        self.assertFalse(result.case_results[0].passed)

    def test_result_row_limit_is_enforced(self) -> None:
        result = SQLJudge((make_case(),), max_result_rows=1).grade(
            "SELECT department FROM students"
        )
        self.assertEqual(result.case_results[0].status, "too_many_rows")

    def test_recursive_query_times_out(self) -> None:
        case = SQLTestCase(
            name="recursive_query",
            setup_sql="CREATE TABLE marker (value INTEGER);",
            expected_rows=((1,),),
        )
        result = SQLJudge(
            (case,), timeout_ms=10, progress_opcodes=100
        ).grade(
            "WITH RECURSIVE counter(value) AS ("
            "SELECT 1 UNION ALL SELECT value + 1 FROM counter "
            "WHERE value < 100000000) SELECT MAX(value) FROM counter"
        )
        self.assertEqual(result.case_results[0].status, "timeout")

    def test_invalid_query_returns_sanitized_feedback(self) -> None:
        result = SQLJudge((make_case(),)).grade(
            "SELECT missing_column FROM students"
        )
        self.assertEqual(result.case_results[0].status, "invalid_sql")
        self.assertNotIn("missing_column", result.case_results[0].feedback)

    def test_empty_and_oversized_queries_are_rejected(self) -> None:
        judge = SQLJudge((make_case(),), max_query_chars=10)
        self.assertEqual(judge.grade("  ").case_results[0].status, "invalid_sql")
        self.assertEqual(
            judge.grade("SELECT department FROM students").case_results[0].status,
            "blocked",
        )

    def test_invalid_trusted_fixture_is_reported_to_integrator(self) -> None:
        invalid_case = SQLTestCase(
            name="broken_fixture",
            setup_sql="CREATE TABL missing_syntax;",
            expected_rows=(),
        )
        with self.assertRaises(FixtureConfigurationError):
            SQLJudge((invalid_case,)).grade("SELECT 1")

    def test_invalid_case_weight_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            make_case(weight=0)


if __name__ == "__main__":
    unittest.main()
