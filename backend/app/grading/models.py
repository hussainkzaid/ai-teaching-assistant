"""Typed data models shared by grading services and their callers."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Literal, Protocol, Sequence, TypeAlias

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
    """Fields consumed from the shared question grading key."""

    @property
    def question_id(self) -> str: ...

    @property
    def question_type(self) -> str: ...

    @property
    def max_points(self) -> float: ...


class RubricItemContract(Protocol):
    """Fields consumed from one shared rubric item."""

    @property
    def criterion(self) -> str: ...

    @property
    def points(self) -> float: ...


class TextGradingKeyContract(GradingKeyContract, Protocol):
    """Additional shared grading-key fields needed for written answers."""

    @property
    def question_text(self) -> str: ...

    @property
    def rubric(self) -> Sequence[RubricItemContract]: ...


@dataclass(frozen=True)
class SQLTestCase:
    """Trusted in-memory database fixture and expected query output."""

    name: str
    setup_sql: str
    expected_rows: tuple[SQLiteRow, ...]
    ordered: bool = False
    weight: float = 1.0

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("A test case must have a non-empty name.")
        if not isinstance(self.setup_sql, str) or not self.setup_sql.strip():
            raise ValueError("A test case must provide trusted setup SQL.")
        if isinstance(self.weight, bool) or not isinstance(
            self.weight, (int, float)
        ):
            raise TypeError("Test case weight must be numeric.")
        if not isfinite(self.weight) or self.weight <= 0:
            raise ValueError("Test case weight must be a positive finite number.")
        if not isinstance(self.expected_rows, tuple):
            raise TypeError("Expected rows must be provided as a tuple.")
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
    """Student-safe result for one test case; hidden fixture data is omitted."""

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
        return True


@dataclass(frozen=True)
class QuestionGradeResult:
    """SQL grading result linked to a question and its point scale."""

    question_id: str
    max_points: float
    grade: GradeResult

    @property
    def points_awarded(self) -> float:
        return self.max_points * self.grade.score_percent / 100

    @property
    def requires_human_review(self) -> bool:
        return self.grade.requires_human_review
