"""Data models shared by the SQL Judge implementation and its callers."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Literal, Protocol, TypeAlias

SQLiteValue: TypeAlias = str | int | float | bytes | None
SQLiteRow: TypeAlias = tuple[SQLiteValue, ...]
CaseStatus: TypeAlias = Literal[
    "passed",
    "incorrect",
    "invalid_sql",
    "blocked",
    "timeout",
    "too_many_rows",
]


class GradingKeyContract(Protocol):
    """Fields SQLJudge consumes from the shared schemas_v2 GradingKey."""

    @property
    def question_id(self) -> str: ...

    @property
    def question_type(self) -> str: ...

    @property
    def max_points(self) -> float: ...


@dataclass(frozen=True)
class SQLTestCase:
    """A trusted in-memory database fixture and its expected query output.

    The fixture SQL must be authored and reviewed by the instructor or project
    team. Never use a student's SQL as fixture setup.
    """

    name: str
    setup_sql: str
    expected_rows: tuple[SQLiteRow, ...]
    ordered: bool = False
    weight: float = 1.0

    def __post_init__(self) -> None:
        """Validate test metadata before it is used for grading."""
        if not self.name.strip():
            raise ValueError("A test case must have a non-empty name.")
        if not self.setup_sql.strip():
            raise ValueError("A test case must provide trusted setup SQL.")
        if not isfinite(self.weight) or self.weight <= 0:
            raise ValueError("Test case weight must be a positive finite number.")
        for row in self.expected_rows:
            if not isinstance(row, tuple):
                raise TypeError("Expected rows must be tuples.")
            for value in row:
                if value is not None and not isinstance(
                    value, (str, int, float, bytes)
                ):
                    raise TypeError("Expected values must be SQLite-compatible.")
                if isinstance(value, float) and not isfinite(value):
                    raise ValueError("Expected float values must be finite.")


@dataclass(frozen=True)
class CaseResult:
    """A student-safe result for one test case.

    Expected rows and fixture details are intentionally excluded so hidden test
    data is not disclosed to students.
    """

    case_number: int
    passed: bool
    status: CaseStatus
    feedback: str
    weight: float


@dataclass(frozen=True)
class GradeResult:
    """Weighted SQL grading summary awaiting instructor or TA approval."""

    score_percent: float
    passed_cases: int
    total_cases: int
    case_results: tuple[CaseResult, ...]

    @property
    def requires_human_review(self) -> bool:
        """Indicate that the score is a suggestion, not a released grade."""
        return True


@dataclass(frozen=True)
class QuestionGradeResult:
    """SQL grading result linked to a shared grading key and point scale."""

    question_id: str
    max_points: float
    grade: GradeResult

    @property
    def points_awarded(self) -> float:
        """Convert the SQL Judge percentage to the question's point scale."""
        return self.max_points * self.grade.score_percent / 100

    @property
    def requires_human_review(self) -> bool:
        """SQL scores remain suggestions until reviewed by teaching staff."""
        return self.grade.requires_human_review
