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
        super().__init__(feedback)
        self.status = status
        self.feedback = feedback


class SQLiteSandbox:
    """Run one student query under read-only permissions and resource limits."""

    _ALLOWED_FUNCTIONS = frozenset(
        {
            "abs",
            "avg",
            "coalesce",
            "count",
            "date",
            "datetime",
            "glob",
            "group_concat",
            "ifnull",
            "iif",
            "instr",
            "julianday",
            "length",
            "like",
            "lower",
            "ltrim",
            "max",
            "min",
            "nullif",
            "printf",
            "replace",
            "round",
            "rtrim",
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
        for name, value in (
            ("timeout_ms", timeout_ms),
            ("max_result_rows", max_result_rows),
            ("progress_opcodes", progress_opcodes),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer.")

        self._timeout_seconds = timeout_ms / 1_000
        self._max_result_rows = max_result_rows
        self._progress_opcodes = progress_opcodes

    def execute(
        self,
        query: str,
        test_case: SQLTestCase,
    ) -> tuple[SQLiteRow, ...]:
        """Run a query against one fixture and enforce execution bounds."""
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
            except (sqlite3.Error, sqlite3.Warning) as exc:
                # Python 3.10/3.11 raise sqlite3.Warning (not Error) for "SELECT ...; DROP ..."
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
        """Allow SELECT/read operations and a small set of SQLite functions."""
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
        error: sqlite3.Error | sqlite3.Warning,
        deadline: float,
    ) -> _StudentQueryFailure:
        """Translate SQLite errors to sanitized student-facing statuses."""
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
