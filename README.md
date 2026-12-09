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
git clone https://github.com/abdulaziz-ahmed-0/ai-teaching-assistant.git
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

### 4. Environment Variables

```bash
cp .env.example .env
```

افتح ملف `.env` وحط الـ API Keys بتاعتك (على الأقل Groq أو Gemini).

### 5. Run the Backend

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 6. Run the Frontend (in another terminal)

```bash
streamlit run frontend/app.py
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
