"""Restricted execution of student SQL against disposable SQLite fixtures."""

from __future__ import annotations

import sqlite3
import time

from .models import CaseStatus, SQLTestCase, SQLiteRow


class FixtureConfigurationError(ValueError):
    """Raised when trusted instructor fixture SQL cannot be initialized."""


class _StudentQueryFailure(Exception):
    """Internal, sanitized failure raised while executing a student query."""

    def __init__(self, status: CaseStatus, feedback: str) -> None:
        """Store a public-safe status and feedback message."""
        super().__init__(feedback)
        self.status = status
        self.feedback = feedback


class SQLiteSandbox:
    """Run a single student query under read-only and resource limits."""

    _ALLOWED_FUNCTIONS = frozenset(
        {
            "abs",
            "avg",
            "coalesce",
            "count",
            "date",
            "datetime",
            "ifnull",
            "instr",
            "julianday",
            "length",
            "lower",
            "max",
            "min",
            "nullif",
            "replace",
            "round",
            "strftime",
            "substr",
            "sum",
            "time",
            "total",
            "trim",
            "upper",
        }
    )

    def __init__(
        self,
        *,
        timeout_ms: int = 1_000,
        max_result_rows: int = 1_000,
        progress_opcodes: int = 1_000,
    ) -> None:
        """Configure execution bounds for each disposable database."""
        if timeout_ms <= 0:
            raise ValueError("timeout_ms must be greater than zero.")
        if max_result_rows <= 0:
            raise ValueError("max_result_rows must be greater than zero.")
        if progress_opcodes <= 0:
            raise ValueError("progress_opcodes must be greater than zero.")

        self._timeout_seconds = timeout_ms / 1_000
        self._max_result_rows = max_result_rows
        self._progress_opcodes = progress_opcodes

    def execute(
        self,
        query: str,
        test_case: SQLTestCase,
    ) -> tuple[SQLiteRow, ...]:
        """Execute a query against one trusted fixture and enforce limits."""
        connection = sqlite3.connect(":memory:")
        try:
            try:
                connection.executescript(test_case.setup_sql)
            except sqlite3.Error as exc:
                raise FixtureConfigurationError(
                    f"Trusted fixture '{test_case.name}' could not be initialized."
                ) from exc

            connection.execute("PRAGMA query_only = ON")
            connection.set_authorizer(self._authorize_action)
            deadline = time.monotonic() + self._timeout_seconds
            connection.set_progress_handler(
                lambda: int(time.monotonic() >= deadline),
                self._progress_opcodes,
            )

            try:
                cursor = connection.execute(query)
                rows = cursor.fetchmany(self._max_result_rows + 1)
            except sqlite3.Error as exc:
                raise self._query_failure(exc, deadline) from exc

            if len(rows) > self._max_result_rows:
                raise _StudentQueryFailure(
                    status="too_many_rows",
                    feedback="Query returned more rows than permitted.",
                )
            return tuple(tuple(row) for row in rows)
        finally:
            connection.close()

    def _authorize_action(
        self,
        action: int,
        first_argument: str | None,
        second_argument: str | None,
        database_name: str | None,
        source: str | None,
    ) -> int:
        """Allow read-only query operations and a small set of safe functions."""
        del database_name, source

        allowed_actions = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ}
        recursive_action = getattr(sqlite3, "SQLITE_RECURSIVE", None)
        if recursive_action is not None:
            allowed_actions.add(recursive_action)

        if action == sqlite3.SQLITE_READ:
            table_name = first_argument or ""
            if table_name.lower().startswith("sqlite_"):
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        if action == sqlite3.SQLITE_FUNCTION:
            function_name = (second_argument or first_argument or "").lower()
            return (
                sqlite3.SQLITE_OK
                if function_name in self._ALLOWED_FUNCTIONS
                else sqlite3.SQLITE_DENY
            )

        return sqlite3.SQLITE_OK if action in allowed_actions else sqlite3.SQLITE_DENY

    @staticmethod
    def _query_failure(
        error: sqlite3.Error,
        deadline: float,
    ) -> _StudentQueryFailure:
        """Translate SQLite errors into feedback that does not expose internals."""
        message = str(error).lower()
        if "not authorized" in message or "authorization denied" in message:
            return _StudentQueryFailure(
                status="blocked",
                feedback="Query uses a blocked or unsupported SQL operation.",
            )
        if "interrupted" in message and time.monotonic() >= deadline:
            return _StudentQueryFailure(
                status="timeout",
                feedback="Query exceeded the allowed execution time.",
            )
        return _StudentQueryFailure(
            status="invalid_sql",
            feedback="Query could not be executed against the test data.",
        )
