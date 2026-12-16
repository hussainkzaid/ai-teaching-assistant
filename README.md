# AI Teaching Assistant

مساعد ذكي للدكاترة والمعيدين والطلبة.
بيولّد مسودات كويزات وامتحانات وواجبات من ملفات المادة، وبيجاوب على أسئلة المادة ومعاها المصادر، وبيقترح درجات للإجابات المكتوبة وأسئلة SQL.
أي محتوى أو درجة بتتعتمد بعد مراجعة الدكتور أو المعيد بس.

> المرجع: صفحة **Architecture (Updated)** وصفحة **Team Roles** في ملف Figma بتاع الفريق.

---

## Tech Stack

| Layer               | Technology                                   |
|---------------------|----------------------------------------------|
| Frontend            | Streamlit                                    |
| Backend (services)  | FastAPI                                      |
| AI workflow         | One orchestrator (LangChain, LangGraph if needed) |
| Vector DB           | Chroma                                       |
| Relational DB       | PostgreSQL + SQLAlchemy + Alembic            |
| SQL grading         | Isolated SQLite sandbox (read-only, time-limited) |
| LLMs                | Groq / Gemini / NVIDIA NIM                   |
| Auth                | JWT + RBAC                                   |

---

## How It Works

1. Instructor uploads course files (PDF / PPTX / DOCX) → parsed, chunked, embedded into the course vector store.
2. Instructor requests a quiz / exam / task → the AI workflow generates a **draft** with answer key, rubric, and sources.
3. Instructor reviews → edit / approve / reject. Nothing is published automatically.
4. Students solve the task in an in-app form.
5. Grading suggests a score + feedback (text rubric grading, SQL run in a sandbox).
6. Instructor / TA approves the final grade → the student sees the result.

---

## Project Structure

```
ai-teaching-assistant/
├── backend/
│   └── app/
│       ├── main.py          # FastAPI entry point
│       ├── core/            # Config, security, auth
│       ├── api/             # API routes (role checks before any AI / data call)
│       ├── db/              # SQLAlchemy models + migrations
│       ├── agents/          # AI workflow (orchestrator) + content generation
│       ├── rag/             # Ingestion + retrieval + course Q&A
│       ├── grading/         # Rubric grading + SQL judge sandbox
│       └── services/        # File storage
├── frontend/                # Streamlit UI
├── docs/
├── scripts/
├── requirements.txt
├── .env.example
└── docker-compose.yml
```

---

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/hussainkzaid/ai-teaching-assistant.git
cd ai-teaching-assistant
```

### 2. Create Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux / Mac
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### Windows: run everything with one double-click

After you create `.env` (step 4), double-click `run_local.bat`. It makes `venv-win`, installs the packages,
creates the database (SQLite by default) and the demo data, then opens two windows: the API on
http://localhost:8000/docs and the frontend on http://localhost:8501. Logs: `run-log.txt`, `api-log.txt`, `ui-log.txt`.

- `check_keys.bat` checks that the Groq and Gemini keys in `.env` work.
- `smoke_real.bat` runs the whole flow on the running API with the real model (upload, generate, submit, grade).

### Course data (DB101)

The course files and their search index are **not** in git (`course_materials/`, `chroma_db/`, `uploads/`,
`app.db` are ignored). With the servers running, double-click `setup_course_data.bat` once. It downloads
Role 5's 18 course files and ready-made Chroma from the team Drive, adds the files to the course and copies
the embeddings into the app's search, so no Gemini quota is used (the free tier allows 100 embedding
requests a minute). Afterwards the course has 18 ready files and about 1046 chunks.

- Do not copy someone's `chroma_db/` folder by hand: its chunks are tied to the file ids in *their* `app.db`.
- `reindex.bat` indexes again only the files that have no chunks (`python scripts/reindex.py --all` for every file).
- `check_all.bat` runs the unit tests, then `full_check.bat` (every API step and every page for every role,
  with the real model). Results: `test-log.txt`, `check-log.txt`.

### 4. Environment Variables

```bash
cp .env.example .env
```

افتح ملف `.env` وحط فيه:

- مفتاح Groq أو Gemini للموديل (`GROQ_API_KEY` أو `GOOGLE_API_KEY`، واختار المزوّد في `DEFAULT_LLM_PROVIDER`).
- `GOOGLE_API_KEY` لازم في كل الأحوال، لأن الـ embeddings بتاعة Gemini.
- `TEACHER_INVITE_CODE`: الكود اللي الدكتور والمعيد بيكتبوه وقت إنشاء الحساب.
- `JWT_SECRET_KEY`: أي نص طويل عشوائي.

ملف `.env` بيتقرا من أول الريبو، سواء شغّلت من أول الريبو أو من `backend`.

### 5. Database

```bash
docker compose up -d postgres
alembic upgrade head
python scripts/seed_data.py
```

الأوامر دي بتتشغل من أول الريبو. آخر أمر بيعمل مادة تجربة وحسابات بتدخل بالإيميل: `doctor@demo-uni.edu` و`ta@demo-uni.edu` و`student1@demo-uni.edu` و`student2@demo-uni.edu`، وكلمة السر `ChangeMe123!` (أو `SEED_PASSWORD` لو حاططه).

### 6. Run the Backend

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

افتح http://localhost:8000/docs عشان تشوف كل المسارات. كل المسارات بتبدأ بـ `/api`، والشرح في `docs/api.md`.

### 7. Run the Frontend (in another terminal)

```bash
streamlit run frontend/app.py
```

الواجهة بتشتغل على بيانات وهمية لوحدها. عشان تكلّم السيرفر الحقيقي:

```bash
# Linux / Mac
USE_MOCK=0 API_BASE_URL=http://localhost:8000 streamlit run frontend/app.py

# Windows (PowerShell)
$env:USE_MOCK="0"; $env:API_BASE_URL="http://localhost:8000"; streamlit run frontend/app.py

# Windows (Command Prompt / cmd)
set USE_MOCK=0&& set API_BASE_URL=http://localhost:8000&& streamlit run frontend/app.py
```

### 8. Tests

```bash
pytest
```

---

## Team Roles

| # | Role                     | Responsibility                                                        | Main folder                          |
|---|--------------------------|-----------------------------------------------------------------------|--------------------------------------|
| 1 | Project Lead / Architect | Architecture, priorities, code review, AI workflow (orchestrator), integration, demo | `backend/app/agents/` (workflow)  |
| 2 | Streamlit Frontend       | Pages, role dashboards, forms, review screens, Arabic / English UI     | `frontend/`                        |
| 3 | Backend / API            | FastAPI, authentication, roles, validation, file upload service        | `backend/app/api/`, `core/`, `services/` |
| 4 | Database / Data          | PostgreSQL, migrations, SQLAlchemy, courses, quizzes, grades, audit trail | `backend/app/db/`               |
| 5 | RAG / LLM                | Parsing, chunking, embeddings, retrieval, course Q&A, citations        | `backend/app/rag/`                 |
| 6 | AI Content Generation    | Exam / quiz / task drafts, difficulty, answer keys, rubrics            | `backend/app/agents/` (content)   |
| 7 | Grading / SQL Judge      | Rubric-based text grading, safe read-only SQL execution, suggested scores | `backend/app/grading/`         |

**Later phases (not in the MVP):** analytics, presentations, topic preparation, multi-agent orchestration.

---

## Development Rules

- Never push directly to `main`.
- Create a branch for every feature: `feature/ingestion`, `feature/exam-generator`...
- Make a Pull Request and ask the Project Lead for review.
- Any change to shared data shapes or endpoints needs approval from every affected role.
- Never commit `.env`, API keys, or real student data.
- Keep commits clean and meaningful.

---

## License

Private - Academic Project
