# Backend API

Owner: Role 3 (Backend / API). The frontend calls these paths through `frontend/api_client.py`.

## Run it

```bash
docker compose up -d postgres
alembic upgrade head
python scripts/seed_data.py          # demo users: doctor, ta, student1, student2
cd backend && uvicorn app.main:app --reload
```

Then open http://localhost:8000/docs. In the frontend set `USE_MOCK=0` and `API_BASE_URL=http://localhost:8000`.

Every request except login and signup needs `Authorization: Bearer <access_token>`.

## Endpoints

| Who | Method and path | Body / query | Returns |
|---|---|---|---|
| anyone | `POST /auth/login` | `{username, password}` | `{access_token, token_type, user}` |
| anyone | `POST /auth/signup` | `{username, name, password, role, invite_code}` | same as login |
| any user | `GET /auth/me` | | `{username, role, name}` |
| any user | `GET /courses` | | `[{id, code, name, role}]` |
| doctor | `POST /courses` | `{code, name}` | course |
| member | `GET /courses/{id}/sql-schema` | | `{ddl, dataset}` |
| doctor/TA | `GET /courses/{id}/sql-datasets` | | `[{id, name, created_at}]` |
| doctor/TA | `POST /courses/{id}/sql-datasets` | `{name, setup_sql}` | `{id, name, ddl}` |
| member | `GET /courses/{id}/files` | | `[{id, course_id, name, size, status, chunks, error}]` |
| doctor/TA | `POST /files` | multipart: `course_id`, `file` | file (status `uploaded`, then `processing` → `ready` or `failed`) |
| doctor/TA | `DELETE /files/{id}` | | `{deleted}` |
| doctor/TA | `POST /content/generate` | Role 6 `ContentRequest` | record |
| doctor/TA | `POST /content/presentation` | Role 6 `PresentationRequest` | record |
| doctor/TA | `GET /reviews` | `?status=pending_review\|approved\|rejected` | `[record]` |
| doctor/TA | `PUT /reviews/{id}` | `{draft}` | record |
| doctor/TA | `POST /reviews/{id}/approve` | | record (quizzes are published to students) |
| doctor/TA | `POST /reviews/{id}/reject` | `{reason}` | record |
| any user | `GET /stats` | | `{files, pending, approved, rejected, submissions, to_grade}` |
| student | `GET /tasks` | | approved records, answers hidden |
| student | `POST /tasks/{id}/submit` | `{answers: {question_id: text}}` | submission |
| student | `GET /submissions/me` | | `[submission]` (AI suggestions hidden) |
| doctor/TA | `GET /submissions` | `?record_id=&only_pending=` | `[submission]` |
| doctor/TA | `PUT /submissions/{id}/grade/{question_id}` | `{score, feedback}` | submission |
| doctor/TA | `POST /submissions/{id}/approve` | `{question_id}` or `{question_id: null}` for all | submission |
| doctor/TA | `POST /submissions/{id}/regrade` | | submission |

## Shapes

- **Record**: `{id, kind: content|presentation, status: pending_review|approved|rejected, course_id, draft, created_by, reject_reason, created_at}`.
  Ids are `a<number>` for quizzes, exams and assignments, and `p<number>` for slides.
  `draft` is Role 6's `ContentDraft` / `PresentationDraft` shape. Question ids are the database ids as strings.
- **Submission**: `{id, record_id, student, student_name, status, answers, results, total, max_total}`.
  Each result is `{status: graded|ai_graded|pending, score, max, feedback, ...}`.

## Grading flow

1. mcq and true_false are graded when the student submits.
2. short_answer, essay and sql get an AI suggestion in the background (Role 7 graders via `agents.workflow`).
3. A doctor or TA accepts the suggestion (`approve`) or types the grade (`grade`).
4. When every answer has an approved grade, the result is released to the student automatically.

SQL questions are graded on the course's SQL dataset. The expected rows are saved when the quiz is approved.

## Notes

- Doctor and TA sign-up needs `TEACHER_INVITE_CODE` in `.env`. Empty means students only.
- `AUTO_ENROLL_ON_SIGNUP=true` puts every new account in every course. This is for the demo; turn it off for real use.
- Deleting a file removes it from disk and the database. Its chunks stay in Chroma until RAG adds a delete function.
