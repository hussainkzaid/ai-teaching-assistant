"""Safe, result-based SQL grading for the Database Teaching Assistant MVP."""

from .models import (
    CaseResult,
    GradeResult,
    GradingKeyContract,
    QuestionGradeResult,
    SQLTestCase,
    SQLiteRow,
    SQLiteValue,
)
from .sql_judge import SQLJudge
from .sql_sandbox import FixtureConfigurationError
from .text_grader import (
    CriterionResult,
    RubricCriterion,
    TextGradeResult,
    TextGrader,
    TextGradingError,
    TextSubmission,
)

__all__ = [
    "CaseResult",
    "CriterionResult",
    "FixtureConfigurationError",
    "GradeResult",
    "GradingKeyContract",
    "QuestionGradeResult",
    "RubricCriterion",
    "SQLJudge",
    "SQLTestCase",
    "SQLiteRow",
    "SQLiteValue",
    "TextGradeResult",
    "TextGrader",
    "TextGradingError",
    "TextSubmission",
]
