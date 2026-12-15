# Database

Owner: Role 4 - Database / Data

## Tables

```mermaid
erDiagram
    users ||--o{ course_members : "joins"
    courses ||--o{ course_members : "has"
    courses ||--o{ course_files : "has"
    courses ||--o{ assessments : "has"
    assessments ||--o{ questions : "contains"
    assessments ||--o{ submissions : "receives"
    users ||--o{ submissions : "submits"
    submissions ||--o{ answers : "contains"
    questions ||--o{ answers : "answered by"
    answers ||--o{ proposed_grades : "AI suggests"
    answers ||--o| approved_grades : "human approves"
    users ||--o{ audit_log : "acts"
    courses ||--o{ presentations : "has"
    courses ||--o{ sql_datasets : "has"
    sql_datasets ||--o{ questions : "SQL questions run on"
    presentations ||--o{ slides : "contains"
```

| Table | What it holds |
|---|---|
| `users` | Everyone who can log in |
| `courses` | One row per course |
| `course_members` | Who is in which course, and their role there: `doctor`, `ta` or `student` |
| `course_files` | Uploaded material. `status` goes `uploaded → processing → ready` (or `failed`), set by RAG ingest |
| `assessments` | Quiz, exam or assignment. `status`: `draft → approved → published`, or `rejected` |
| `sql_datasets` | The course's practice database (CREATE TABLE + INSERT), written once by the doctor/TA. Every SQL question runs on one |
| `questions` | Questions of an assessment, with answer key, rubric, max score and sources |
| `submissions` | One per student per assessment. `status`: `submitted → graded → released` |
| `answers` | The student's answer to each question |
| `proposed_grades` | AI suggestions. Never shown to students |
| `approved_grades` | The human-approved grade. The only grade a student sees, after release |
| `presentations` | AI lecture-slide drafts for the doctor. `status`: `draft → approved`, or `rejected`. Approved slides are shown to the course's students |
| `slides` | Slides of a presentation: number, title, bullets, speaker notes, sources |
| `audit_log` | Every approve / edit / reject / publish / release, with who and when |

## Rules the database enforces

- A published assessment must have an approver (`ck_assessments_published_needs_approval`).
- A student can submit an assessment once (`uq_submissions_assessment_student`).
- One approved grade per answer (`uq_approved_grades_answer_id`).
- Roles, statuses, question types and difficulties are limited to the allowed values by CHECK constraints.

## Who calls what

Only the API layer (Role 3) imports `app.db.repository`. AI code (Roles 1, 5, 6, 7) returns data;
the API layer saves it.

| Use case | Function |
|---|---|
| Login | `get_user_by_username` |
| Check access to a course | `get_member_role` |
| Upload a file | `add_course_file`, then `set_file_status` from ingest |
| Save AI draft | `save_draft` |
| Review a draft | `update_draft_questions`, `approve_assessment`, `reject_assessment` |
| Publish | `publish_assessment` |
| Save the course's SQL practice database | `create_sql_dataset` (the script is test-run first) |
| Tables to give the model when generating SQL questions | `get_sql_schema_ddl` → Role 6's `sql_schema_ddl` |
| Test case for grading a SQL answer | `get_sql_test_case` → build Role 7's `SQLTestCase` |
| Save AI slide draft | `save_presentation_draft` |
| Review slides | `update_presentation_slides`, `approve_presentation`, `reject_presentation` |
| Student submits | `submit_answers` |
| Save AI grade | `save_proposed_grade` |
| Review screen | `list_pending_reviews` |
| Approve a grade | `approve_grade` (no score = accept AI score; with score = edited) |
| Release results | `release_results` |
| Student sees result | `get_student_result` |

Repository functions don't commit. `get_session()` commits once at the end of each request.
They raise `RepositoryError` when a request breaks a data rule; map it to HTTP 400/409.

## SQL questions

1. The doctor/TA writes the course dataset once (`create_sql_dataset`).
2. Role 6 generates SQL questions using `get_sql_schema_ddl(dataset)`; each SQL question is saved with `sql_dataset_id`.
3. When the quiz is **approved**, `approve_assessment` runs every SQL `answer_key` on its dataset and stores the result in `questions.sql_expected_rows`. If a model answer doesn't run, approval is refused.
4. When grading, the API calls `get_sql_test_case(question_id)` and passes it to Role 7's `SQLJudge` as an `SQLTestCase`. Student queries only ever run in Role 7's sandbox.
