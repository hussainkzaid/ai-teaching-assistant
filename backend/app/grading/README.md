# Grading / SQL Judge (Role 7)

This package provides two grading services:

- `SQLJudge` runs student SQL against disposable in-memory SQLite fixtures and
  compares result sets with instructor-approved expected rows.
- `TextGrader` asks the shared AI workflow for structured rubric assessments
  and validates every returned score before producing a suggestion.

Both return **suggestions**, never final or released grades. An instructor or TA
must review and approve every result. This package deliberately does not create
LLM clients, authenticate users, access PostgreSQL, persist grades, or publish
results; those concerns belong to the AI, API, and database roles.

## SQL question contract

`SQLJudge.grade_for_question()` accepts an object satisfying the structural
`GradingKeyContract` (`question_id`, `question_type`, `max_points`), including
the future shared Pydantic grading-key schema. SQL fixtures are passed
separately:

```python
from app.grading import SQLJudge, SQLTestCase

cases = (
    SQLTestCase(
        name="department_counts",
        setup_sql="""
            CREATE TABLE students (department TEXT NOT NULL);
            INSERT INTO students (department) VALUES ('CS'), ('CS'), ('IS');
        """,
        expected_rows=(("CS", 2), ("IS", 1)),
    ),
)

judge = SQLJudge(cases)
result = judge.grade_for_question(grading_key, student_query)

print(result.question_id)
print(result.points_awarded, "/", result.max_points)
print(result.grade.score_percent)
print(result.requires_human_review)  # Always True
```

The backend must load the trusted cases belonging to `grading_key.question_id`
before constructing the judge. `GradingKey.sql_setup` is generated content and
is intentionally **not** executed. A teacher must review database setup and
expected output before they become fixtures. Never put a student query in
`setup_sql`.

Each fixture receives a fresh in-memory SQLite database. Once fixture setup
finishes, query-only mode, SQLite's authorizer, a progress timeout, a query-size
limit, and a result-row limit restrict student execution. Row order is ignored
unless `ordered=True`; duplicate rows always count. A successful response hides
expected rows and fixture SQL.

The SQLite authorizer and query bounds are useful controls for this academic MVP,
not a complete hostile multi-tenant production boundary. Before production use,
run untrusted queries in a separate process or container with operating-system
CPU and memory limits and no network access.

## Written-answer contract

The AI workflow owner supplies a preconfigured LangChain-compatible chat model.
It must use `temperature=0`; `TextGrader` does not instantiate a provider or
read API keys:

```python
from app.grading import TextGrader

grader = TextGrader(shared_chat_model)
suggestion = grader.grade_for_question(grading_key, student_answer)
print(suggestion.question_id)
print(suggestion.points_awarded, "/", suggestion.max_points)
```

`grade_for_question()` accepts the shared grading-key shape (`question_id`,
`question_type`, `question_text`, `max_points`, and rubric items with `criterion`
and `points`). It supports `short_answer` and `essay`; objective and SQL
questions use their appropriate graders. The lower-level `grade(TextSubmission)`
API remains available when a caller already has a `TextSubmission`.

The student answer is serialized as task data and explicitly treated as
untrusted input. The grader rejects missing or duplicated criteria, unknown
criterion IDs, missing explanations, non-finite scores, and scores outside each
criterion's allowed range.

## Integration boundary with other roles

- Role 1 supplies the configured chat model to `TextGrader`.
- Role 3's grading API loads a submission, question/grading key, and instructor
  fixtures, then calls these services. It is also responsible for authorization,
  returning sanitized suggestions, and enforcing the human-approval step.
- Role 4 stores questions, trusted fixtures, submissions, proposed grades, and
  approval/audit records. This package has no database connection.
- Role 6 supplies the shared question and rubric schemas. No shared schema is
  changed here; the SQL adapter consumes the minimal structural protocol.

The API and persistence modules in the repository are owned by other roles and
must call this package rather than putting SQL execution or model grading in a
route handler.

## Run tests

From the repository root:

```powershell
python -m pytest backend\app\grading\tests -q
```
