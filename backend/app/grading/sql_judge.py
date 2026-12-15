"""Result-based SQL grading orchestration."""

from __future__ import annotations

from collections import Counter
from math import isfinite
from typing import Sequence

from .models import (
    CaseResult,
    CaseStatus,
    GradeResult,
    GradingKeyContract,
    QuestionGradeResult,
    SQLTestCase,
    SQLiteRow,
)
from .sql_sandbox import SQLiteSandbox, _StudentQueryFailure


class SQLJudge:
    """Compare student SELECT-query results with trusted instructor test cases."""

    def __init__(
        self,
        test_cases: Sequence[SQLTestCase],
        *,
        timeout_ms: int = 1_000,
        max_result_rows: int = 1_000,
        max_query_chars: int = 10_000,
        progress_opcodes: int = 1_000,
    ) -> None:
        self._test_cases = tuple(test_cases)
        if not self._test_cases:
            raise ValueError("At least one test case is required.")
        if (
            isinstance(max_query_chars, bool)
            or not isinstance(max_query_chars, int)
            or max_query_chars <= 0
        ):
            raise ValueError("max_query_chars must be a positive integer.")

        self._sandbox = SQLiteSandbox(
            timeout_ms=timeout_ms,
            max_result_rows=max_result_rows,
            progress_opcodes=progress_opcodes,
        )
        self._max_query_chars = max_query_chars

    def grade(self, query: str) -> GradeResult:
        """Grade a query by weighted result comparison without publishing it."""
        if not isinstance(query, str) or not query.strip():
            return self._failed_result(
                status="invalid_sql",
                feedback="Submit a non-empty SQL query.",
            )
        if len(query) > self._max_query_chars:
            return self._failed_result(
                status="blocked",
                feedback="Query exceeds the maximum permitted length.",
            )

        case_results: list[CaseResult] = []
        for case_number, test_case in enumerate(self._test_cases, start=1):
            try:
                actual_rows = self._sandbox.execute(query, test_case)
            except _StudentQueryFailure as failure:
                case_results.append(
                    CaseResult(
                        case_number=case_number,
                        passed=False,
                        status=failure.status,
                        feedback=failure.feedback,
                        weight=test_case.weight,
                    )
                )
                continue

            passed = self._rows_match(
                actual_rows,
                test_case.expected_rows,
                ordered=test_case.ordered,
            )
            case_results.append(
                CaseResult(
                    case_number=case_number,
                    passed=passed,
                    status="passed" if passed else "incorrect",
                    feedback=(
                        "Output matches this test case."
                        if passed
                        else "Output does not match this test case."
                    ),
                    weight=test_case.weight,
                )
            )

        total_weight = sum(case.weight for case in self._test_cases)
        earned_weight = sum(
            result.weight for result in case_results if result.passed
        )
        return GradeResult(
            score_percent=round(earned_weight / total_weight * 100, 2),
            passed_cases=sum(result.passed for result in case_results),
            total_cases=len(self._test_cases),
            case_results=tuple(case_results),
        )

    def grade_for_question(
        self,
        grading_key: GradingKeyContract,
        student_query: str,
    ) -> QuestionGradeResult:
        """Link a SQL result to the shared grading-key ID and point scale.

        Test cases are supplied separately and must be instructor-reviewed.
        The model-generated ``sql_setup`` field is intentionally not executed.
        """
        if grading_key.question_type != "sql":
            raise ValueError("SQLJudge can only grade a SQL question.")

        question_id = grading_key.question_id
        if not isinstance(question_id, str) or not question_id.strip():
            raise ValueError("The grading key must have a non-empty question_id.")

        max_points = grading_key.max_points
        if (
            isinstance(max_points, bool)
            or not isinstance(max_points, (int, float))
            or not isfinite(max_points)
            or max_points <= 0
        ):
            raise ValueError("The grading key must have a positive finite max_points.")

        return QuestionGradeResult(
            question_id=question_id,
            max_points=float(max_points),
            grade=self.grade(student_query),
        )

    def _failed_result(
        self,
        *,
        status: CaseStatus,
        feedback: str,
    ) -> GradeResult:
        """Return a zero-score result for input rejected before execution."""
        case_results = tuple(
            CaseResult(
                case_number=index,
                passed=False,
                status=status,
                feedback=feedback,
                weight=test_case.weight,
            )
            for index, test_case in enumerate(self._test_cases, start=1)
        )
        return GradeResult(
            score_percent=0.0,
            passed_cases=0,
            total_cases=len(self._test_cases),
            case_results=case_results,
        )

    @staticmethod
    def _rows_match(
        actual_rows: tuple[SQLiteRow, ...],
        expected_rows: tuple[SQLiteRow, ...],
        *,
        ordered: bool,
    ) -> bool:
        """Compare rows, preserving duplicates and optional ordering."""
        if ordered:
            return actual_rows == expected_rows
        return Counter(actual_rows) == Counter(expected_rows)
