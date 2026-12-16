"""Whole flow through the API on SQLite with a fake model: sign-up, course, SQL tables,
generate, review, publish, submit, AI suggestion, approve, release, files, log out.

No keys, no network, no Postgres. Skipped when FastAPI / SQLAlchemy / LangChain are missing.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

for pkg in ("fastapi", "sqlalchemy", "httpx", "jwt", "langchain_core", "pydantic_settings", "email_validator"):
    pytest.importorskip(pkg)

from fastapi.testclient import TestClient  # noqa: E402

A = "/api"

DRAFT_QUESTIONS = [
    {"id": "q1", "question_text": "Which key identifies each row?", "question_type": "mcq",
     "options": ["Primary key", "Foreign key", "Index", "View"], "model_answer": "Primary key",
     "rubric": [{"criterion": "correct", "points": 2}], "sources": [], "difficulty": "easy", "points": 2},
    {"id": "q2", "question_text": "Explain what a foreign key is.", "question_type": "short_answer",
     "options": [], "model_answer": "A column that refers to a primary key",
     "rubric": [{"criterion": "definition", "points": 3}], "sources": [], "difficulty": "easy", "points": 3},
    {"id": "q3", "question_text": "List all student names.", "question_type": "sql", "options": [],
     "model_answer": "SELECT name FROM students", "rubric": [{"criterion": "rows", "points": 5}],
     "sources": [], "difficulty": "easy", "points": 5},
]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.db import models  # noqa: F401
    from app.db import session as db_session
    import app.agents.workflow as wf

    engine = db_session.make_engine(f"sqlite:///{tmp_path / 'api.db'}")
    db_session.Base.metadata.create_all(engine)
    monkeypatch.setattr(db_session, "_engine", engine)
    monkeypatch.setattr(db_session, "_SessionLocal", None)
    monkeypatch.setattr(settings, "TEACHER_INVITE_CODE", "teach")
    import app.services.file as file_service
    monkeypatch.setattr(file_service, "UPLOAD_DIR", tmp_path / "uploads")
    # never touch the real vector store: deleting test file 1 of course 1 used to wipe the real course's chunks
    monkeypatch.setattr(settings, "CHROMA_PERSIST_DIRECTORY", str(tmp_path / "chroma"))

    real = wf._run_task_sync

    def fake(task, ctx):  # the model is faked; SQL grading is real
        task = wf.TASK_ALIASES.get(task, task)
        if task == "create_content":
            return {"status": "draft", "course_id": ctx["course_id"], "title": "Keys quiz",
                    "content_type": ctx["content_type"], "topic": ctx["topic"], "difficulty": ctx["difficulty"],
                    "requested_questions": 3, "warnings": [], "questions": [dict(q) for q in DRAFT_QUESTIONS]}
        if task == "create_presentation":
            return {"status": "draft", "course_id": ctx["course_id"], "title": "Keys", "topic": ctx["topic"],
                    "requested_slides": 1, "slides": [{"id": "s1", "number": 1, "title": "Primary keys",
                                                       "bullets": ["unique", "not null"], "speaker_notes": "",
                                                       "sources": []}]}
        if task == "grade_submission":
            monkeypatch.setattr(wf, "_grade_text", lambda **k: {"score": k["max_points"] / 2, "feedback": "half",
                                                                "details": {"criteria": []}})
        return real(task, ctx)

    monkeypatch.setattr(wf, "_run_task_sync", fake)
    from app.main import app
    return TestClient(app)


def _ok(r, code=200):
    assert r.status_code == code, (r.request.method, str(r.request.url), r.status_code, r.text[:300])
    return r.json() if r.content else None


def _login(c, email):
    tok = _ok(c.post(A + "/auth/login", json={"email": email, "password": "Passw0rd!"}))
    return {"Authorization": "Bearer " + tok["access_token"]}, tok


def test_whole_flow(client):
    c = client
    _ok(c.post(A + "/auth/register", json={"name": "Dr Sara", "email": "sara@uni.edu", "phone": "+201000000001",
                                           "role": "doctor", "password": "Passw0rd!", "invite_code": "teach"}), 201)
    assert c.post(A + "/auth/register", json={"name": "Xy", "email": "x@uni.edu", "phone": "+201000000009",
                                              "role": "doctor", "password": "Passw0rd!",
                                              "invite_code": "wrong"}).status_code == 403
    H, _ = _login(c, "sara@uni.edu")
    assert _ok(c.get(A + "/auth/me", headers=H))["role"] == "doctor"

    cid = _ok(c.post(A + "/courses/", json={"name": "Databases", "code": "DB101"}, headers=H), 201)["id"]
    _ok(c.post(A + f"/courses/{cid}/sql-datasets", headers=H, json={
        "name": "Uni", "setup_sql": "CREATE TABLE students(id INTEGER PRIMARY KEY, name TEXT); "
                                   "INSERT INTO students VALUES (1,'Ali'),(2,'Mona');"}), 201)
    assert "CREATE TABLE students" in _ok(c.get(A + f"/courses/{cid}/sql-schema", headers=H))["ddl"]

    _ok(c.post(A + "/auth/register", json={"name": "Omar", "email": "omar@uni.edu", "phone": "+201000000002",
                                           "role": "student", "password": "Passw0rd!"}), 201)
    S, _ = _login(c, "omar@uni.edu")
    assert c.post(A + "/content/generate", headers=S, json={"course_id": cid, "content_type": "quiz",
                                                            "topic": "Keys", "difficulty": "easy"}).status_code == 403

    content = _ok(c.post(A + "/content/generate", headers=H, json={
        "course_id": cid, "content_type": "quiz", "topic": "Keys", "difficulty": "easy",
        "question_types": ["mcq", "short_answer", "sql"]}), 201)
    slides = _ok(c.post(A + "/content/presentation", headers=H, json={"course_id": cid, "topic": "Keys"}), 201)
    assert content["status"] == "pending_review" and len(_ok(c.get(A + "/reviews/pending", headers=H))) == 1

    body = {**content["body"], "title": "Keys quiz v2"}
    _ok(c.put(A + f"/reviews/{content['id']}/edit", json={"body": body}, headers=H))
    pub = _ok(c.post(A + f"/reviews/{content['id']}/approve", json={"comment": "ok"}, headers=H))
    assert pub["status"] == "published" and pub["body"]["title"] == "Keys quiz v2"
    rej = _ok(c.post(A + f"/reviews/presentations/{slides['id']}/reject", json={"comment": "short"}, headers=H))
    assert rej["status"] == "rejected" and rej["reject_reason"] == "short"

    tasks = _ok(c.get(A + "/content/published", headers=S))
    questions = tasks["content"][0]["body"]["questions"]
    assert all("model_answer" not in q for q in questions)
    ids = [q["id"] for q in questions]
    sub = _ok(c.post(A + "/submissions/", headers=S, json={"content_id": content["id"], "answers": [
        {"question_id": ids[0], "answer": "Primary key"}, {"question_id": ids[1], "answer": "refers to a table"},
        {"question_id": ids[2], "answer": "SELECT name FROM students"}]}), 201)
    assert sub["results"][ids[0]] == {"status": "graded", "score": 2.0, "max": 2.0, "feedback": ""}
    assert c.post(A + "/submissions/", headers=S, json={"content_id": content["id"], "answers": []}).status_code == 409

    staff_view = _ok(c.get(A + "/submissions/?only_pending=true", headers=H))[0]
    assert staff_view["results"][ids[1]]["status"] == "ai_graded"
    assert staff_view["results"][ids[2]]["score"] == 5.0  # SQL graded on the course tables
    mine = _ok(c.get(A + "/submissions/me", headers=S))[0]
    assert mine["results"][ids[1]]["status"] == "pending"  # AI suggestion hidden from the student

    sid = staff_view["id"]
    _ok(c.put(A + f"/grading/{sid}/questions/{ids[1]}", json={"score": 2.5, "feedback": "good"}, headers=H))
    done = _ok(c.post(A + f"/grading/{sid}/accept", json={}, headers=H))
    assert done["status"] == "released" and done["total"] == 9.5
    assert _ok(c.get(A + f"/grading/{sid}/result", headers=S))["final_score"] == 9.5

    stats = _ok(c.get(A + "/reviews/stats", headers=H))
    assert stats["approved"] == 1 and stats["rejected"] == 1 and stats["submissions"] == 1

    f = _ok(c.post(A + "/files/upload", data={"course_id": str(cid)},
                   files={"file": ("a.pdf", b"%PDF-1.4 x")}, headers=H), 201)
    assert [x["status"] for x in _ok(c.get(A + f"/files/course/{cid}", headers=H))] == ["failed"]  # not a real PDF
    _ok(c.delete(A + f"/files/{f['id']}", headers=H), 204)

    _, tok = _login(c, "sara@uni.edu")
    _ok(c.request("DELETE", A + "/auth/logout", json={"refresh_token": tok["refresh_token"]}, headers=H), 204)
    assert c.request("GET", A + "/auth/refresh", json={"refresh_token": tok["refresh_token"]}).status_code == 401


def test_other_course_is_forbidden(client):
    c = client
    for email, role in (("a@uni.edu", "doctor"), ("b@uni.edu", "doctor")):
        _ok(c.post(A + "/auth/register", json={"name": "Dr", "email": email, "phone": "+201000000003",
                                               "role": role, "password": "Passw0rd!", "invite_code": "teach"}), 201)
    HA, _ = _login(c, "a@uni.edu")
    HB, _ = _login(c, "b@uni.edu")
    cid = _ok(c.post(A + "/courses/", json={"name": "Course A", "code": "A1"}, headers=HA), 201)["id"]
    assert c.get(A + f"/files/course/{cid}", headers=HB).status_code == 403
    assert c.post(A + "/content/generate", headers=HB, json={"course_id": cid, "content_type": "quiz",
                                                             "topic": "x", "difficulty": "easy"}).status_code == 403
