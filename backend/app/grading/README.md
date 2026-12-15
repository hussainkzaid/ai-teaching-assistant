# Grading / SQL Judge

The Grading / SQL Judge role is a small, isolated component for the Database
Teaching Assistant project. It grades written answers against instructor
rubrics using structured model output and checks student SQL queries against
instructor-authored test cases using temporary in-memory SQLite databases.


### Responsibilities

- Define trusted test fixtures and expected result sets with the instructor.
- Grade written answers criterion by criterion against an instructor rubric.
- Return criterion-level explanations and a reviewer-facing summary.
- Use the shared AI workflow model through `with_structured_output()` and
  `batch()`; the shared model wrapper is responsible for configuring
  `temperature=0`.
- Execute student queries only against disposable in-memory SQLite databases.
- Compare returned rows with expected results, including optional row ordering
  and weighted test cases.
- Enforce read-only query permissions, an execution timeout, query-size limit,
  and maximum result-row limit.
- Return a proposed percentage and sanitized per-test feedback.
- Keep instructor / TA approval as a required step before a grade is released.
- Coordinate the integration contract with the Backend and Database owners.

### Out of scope for the three-day MVP

- Executing student SQL against the production application database.
- Supporting arbitrary SQL dialects or multi-statement scripts.
- Automatically approving or publishing grades.
- Building a full container orchestration service for untrusted queries.
- SQL grading in a live, concurrent production system.

## Project structure

```text
sql_judge/
├── README.md
├── __init__.py
├── core.py
├── example.py
├── models.py
├── sql_judge.py
├── sql_sandbox.py
├── text_grader.py
└── tests/
    ├── test_core.py
    └── test_text_grader.py
```

`core.py` remains as a compatibility re-export. New integrations should import
from the package root or the focused `sql_judge.py` / `sql_sandbox.py` modules.

## Requirements

- Python 3.10 or later
- The standalone SQL Judge uses only the Python standard library.
- Integrating with the shared `schemas_v2.GradingKey` requires `pydantic>=2`,
  listed in the project-root `requirements.txt`.

## Run the example

From the project root:

```bash
python -m sql_judge.example
```

The example creates disposable in-memory fixtures, grades a query, and prints
the proposed score. It does not connect to a real database.

## Run the tests

From the project root:

```bash
python -m unittest discover -s sql_judge/tests -v
```

The tests cover SQL results and safety limits, plus structured-output batching,
criterion-level scoring, invalid model responses, and human-review behavior.

## SQL grading

```python
from sql_judge import SQLJudge, SQLTestCase

case = SQLTestCase(
    name="count_students_by_department",
    setup_sql="""
        CREATE TABLE students (department TEXT NOT NULL);
        INSERT INTO students (department) VALUES ('CS'), ('CS'), ('IS');
    """,
    expected_rows=(("CS", 2), ("IS", 1)),
    ordered=False,
    weight=1.0,
)

judge = SQLJudge((case,), timeout_ms=1000, max_result_rows=1000)
result = judge.grade(
    "SELECT department, COUNT(*) FROM students GROUP BY department"
)

print(result.score_percent)
print(result.requires_human_review)  # Always True
```

`setup_sql` is trusted instructor / project fixture code. Never populate it
with student-submitted SQL. Student queries are provided only to
`SQLJudge.grade()`.

## Integration contract

The Backend / Streamlit layer should call:

```python
result = judge.grade(student_query)
```

It may display `score_percent` as a **suggested** score and show the sanitized
`feedback` values to the reviewer. The application must keep final grade
approval and release in the instructor / TA workflow. Do not expose hidden
expected rows or fixture SQL to students.

The Database owner supplies instructor-approved fixtures. The SQL Judge must
not receive credentials or a connection to the production application
database.

### Using `schemas_v2.GradingKey`

For a SQL question, the caller should load the instructor-reviewed
`SQLTestCase` fixtures associated with that question, then pass the shared
grading key to `grade_for_question`:

```python
# `grading_key` is a schemas_v2.GradingKey.
# `question_test_cases` are trusted fixtures loaded for grading_key.question_id.
judge = SQLJudge(question_test_cases)
result = judge.grade_for_question(grading_key, student_query)

print(result.question_id)
print(result.points_awarded, "/", result.max_points)
print(result.grade.score_percent)
```

`grade_for_question` consumes `question_id`, `question_type`, and `max_points`
from the shared contract. Test fixtures remain separate from the grading key:
the `sql_setup` field in a generated key is not executed because generated SQL
setup is not a trusted fixture. The backend or instructor must provide
reviewed `SQLTestCase` objects, including their expected rows.

## Text-answer grading

The project Lead / AI workflow owner supplies the shared chat model, configured
with `temperature=0`. `TextGrader` adds the structured-output schema and batches
submissions; it does not create a provider client or read API credentials.

```python
from sql_judge import RubricCriterion, TextGrader, TextSubmission

# `chat_model` comes from the shared AI workflow and must use temperature=0.
grader = TextGrader(chat_model)
submission = TextSubmission(
    question="Explain why indexes improve lookup performance.",
    answer="An index lets the database find rows without scanning every row.",
    rubric=(
        RubricCriterion(
            criterion_id="lookup",
            description="Explains that indexes reduce the rows that must be scanned.",
            max_points=2.0,
        ),
        RubricCriterion(
            criterion_id="tradeoff",
            description="Mentions an index cost or tradeoff.",
            max_points=1.0,
        ),
    ),
)
result = grader.grade(submission)

print(result.score_percent)
print(result.reviewer_summary)
for criterion in result.criteria:
    print(criterion.criterion_id, criterion.awarded_points, criterion.explanation)
```

For several submissions, call `grader.grade_batch(submissions)` to use the
shared model's `batch()` operation. The returned score and explanations are
suggestions; the instructor / TA must review them before release.

## Safety model and limitations

This MVP uses several layers of restriction:

1. A fresh SQLite `:memory:` database is created for each test case.
2. The database is switched to query-only mode after trusted fixture setup.
3. SQLite's authorizer permits SELECT / table reads and an allowlist of common
   scalar and aggregate functions; writes, PRAGMAs, attachment, and other
   operations are denied.
4. A progress handler interrupts long-running queries.
5. Query length and returned row count are capped.
6. Feedback does not include raw SQLite error messages or hidden expected rows.

These controls are appropriate for a local classroom MVP, not a complete
security boundary for hostile, multi-tenant production workloads. Before
production use, run each submission in a separate process or container with
operating-system CPU / memory limits, no network access, disposable databases,
and security review. Keep fixtures small and trusted.

## Grading behavior

- Rows are compared without regard to order by default, while duplicate rows
  still count.
- Set `ordered=True` when the rubric requires a specific ordering.
- Each test case can have a positive `weight`; the score is the percentage of
  total weight passed.
- SQL errors, blocked operations, timeouts, or result-limit violations earn no
  points for the affected test case.
- Text scores are calculated from validated criterion-level model scores; an
  unknown/missing criterion, invalid score, or malformed response raises
  `TextGradingError` instead of producing a success-shaped fallback.
- A score is always a recommendation: `requires_human_review` is always true.
