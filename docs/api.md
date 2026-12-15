# Backend API

Owner: Role 3 (Mohamed). Every path starts with `/api`. Open http://localhost:8000/docs to try them.
Every request except register and login needs `Authorization: Bearer <access_token>`.
Doctor/TA routes also check that the user is a doctor/TA **of that course**.

| Who | Method and path | Body / query | Returns |
|---|---|---|---|
| anyone | `POST /api/auth/register` | `{name, email, phone, role, password, invite_code}` | user. Doctor/TA need `TEACHER_INVITE_CODE` |
| anyone | `POST /api/auth/login` | `{email, password}` | `{access_token, refresh_token}` |
| anyone | `GET /api/auth/refresh` | `{refresh_token}` | new tokens |
| user | `DELETE /api/auth/logout` | `{refresh_token}` | 204, the refresh token is revoked |
| user | `GET /api/auth/me` | | `{id, name, email, phone, role, username}` |
| user | `GET /api/courses/` | | my courses |
| member | `GET /api/courses/{id}` | | course |
| doctor/TA | `POST /api/courses/` · `PUT/DELETE /api/courses/{id}` | `{name, code}` | course |
| member | `GET /api/courses/{id}/sql-schema` | | `{ddl, dataset}` |
| doctor/TA | `GET/POST /api/courses/{id}/sql-datasets` | `{name, setup_sql}` | SQL tables of the course |
| doctor/TA | `POST /api/files/upload` | form: `course_id`, `file` | file; ingestion runs in the background |
| member | `GET /api/files/course/{course_id}` | | files with `status` and `chunks` |
| doctor/TA | `DELETE /api/files/{id}` | | 204; also removes its chunks from Chroma |
| doctor/TA | `POST /api/content/generate` | `ContentRequest` | content (`pending_review`) |
| doctor/TA | `POST /api/content/presentation` | `PresentationRequest` | slides (`pending_review`) |
| student | `GET /api/content/published` | | `{content, presentations}`, answers hidden |
| doctor/TA | `GET /api/content/{id}` · `GET /api/content/course/{id}` · `DELETE /api/content/{id}` | | content |
| doctor/TA | `GET /api/reviews/` | `?status=pending_review\|published\|rejected` | content of my courses |
| doctor/TA | `GET /api/reviews/pending` | | pending content |
| doctor/TA | `PUT /api/reviews/{id}/edit` | `{body}` | content |
| doctor/TA | `POST /api/reviews/{id}/approve` · `/reject` | `{comment}` | content (approve = published to students) |
| doctor/TA | `GET /api/reviews/presentations` · `PUT .../{id}/edit` · `POST .../{id}/approve` · `.../reject` | | slides |
| user | `GET /api/reviews/stats` | | `{files, pending, approved, rejected, submissions, to_grade}` |
| student | `POST /api/submissions/` | `{content_id, answers: [{question_id, answer}]}` | submission; mcq/true_false graded at once, AI suggestion for the rest in the background |
| student | `GET /api/submissions/me` | | my submissions (AI suggestions hidden) |
| doctor/TA | `GET /api/submissions/` | `?content_id=&only_pending=` | submissions of my courses |
| user | `GET /api/submissions/{id}` | | one submission (a student only sees their own) |
| doctor/TA | `POST /api/grading/{id}/propose` | | ask the AI again |
| doctor/TA | `GET /api/grading/{id}` | | `{status, proposed_score, final_score, ...}` |
| doctor/TA | `POST /api/grading/{id}/approve` | `{final_score, feedback}` | approve the whole submission |
| doctor/TA | `PUT /api/grading/{id}/questions/{question_id}` | `{score, feedback}` | the doctor's grade for one question |
| doctor/TA | `POST /api/grading/{id}/accept` | `{question_id}` or `{}` for all | accept the AI suggestion |
| user | `GET /api/grading/{id}/result` | | final result after approval |

Data is stored through `app/db/api_repository.py` (async), which uses the tables and rules in
`app/db/repository.py`. Results are released to the student when every answer has an approved grade.
