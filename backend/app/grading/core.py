"""Backward-compatible imports for the split SQL Judge modules."""

from .sql_judge import SQLJudge
from .sql_sandbox import FixtureConfigurationError

__all__ = ["FixtureConfigurationError", "SQLJudge"]
