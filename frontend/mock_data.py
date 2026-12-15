"""Fake data for the frontend until Role 3's API is ready.

Everything here has EXACTLY the shape of Role 6's JSON
(ContentDraft / PresentationDraft in backend/app/agents/schemas.py),
so switching to the real API later changes nothing in the pages.
backend/tests/test_frontend_mock.py checks that shape against the real schemas.
"""
import copy
import uuid
from datetime import datetime, timezone

COURSES = [
    {"id": "db101", "name": "قواعد البيانات (Databases)"},
    {"id": "os201", "name": "نظم التشغيل (Operating Systems)"},
]

# The SQL sandbox of the course (Role 7 provides the real one).
COURSE_SQL_DDL = {
    "db101": "CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT, gpa REAL);",
}

USERS = {  # demo accounts, mock mode only
    "dr_ahmed": {"password": "demo", "role": "doctor", "name": "د. أحمد"},
    "ta_sara": {"password": "demo", "role": "ta", "name": "م. سارة"},
    "student_ali": {"password": "demo", "role": "student", "name": "علي"},
}

TEACHER_INVITE_CODE = "teach2026"  # mock only; the real one is checked by the backend

SOURCES = [
    {"source_id": "S1", "file_name": "db_lecture_2.pdf", "page": 4,
     "snippet": "A primary key uniquely identifies each row in a table and cannot be NULL."},
    {"source_id": "S2", "file_name": "db_lecture_2.pdf", "page": 5,
     "snippet": "A foreign key is a column that refers to the primary key of another table."},
    {"source_id": "S3", "file_name": "db_lecture_3.pdf", "page": 1,
     "snippet": "Normalization splits data into related tables to remove redundancy."},
]


def _now():
    return datetime.now(timezone.utc).isoformat()


def _rubric(points, labels=("Gives the correct idea", "Explains it clearly")):
    each = round(points / len(labels), 2)
    items = [{"criterion": c, "points": each} for c in labels]
    items[-1]["points"] = round(points - each * (len(labels) - 1), 2)
    return items


def _question(qtype, topic, points, difficulty, n, sql_ddl):
    src = [copy.deepcopy(SOURCES[n % len(SOURCES)])]
    base = {"question_type": qtype, "options": [], "sql_setup": None, "sources": src,
            "id": "q_" + uuid.uuid4().hex[:8], "difficulty": difficulty, "points": points,
            "total_points": points, "rubric": _rubric(points)}
    if qtype == "mcq":
        base.update(question_text=f"[{n + 1}] Which option best describes: {topic}?",
                    options=[f"{topic}: definition A", f"{topic}: definition B",
                             f"{topic}: definition C", f"{topic}: definition D"],
                    model_answer=f"{topic}: definition A")
    elif qtype == "true_false":
        base.update(question_text=f"[{n + 1}] The following statement about {topic} is always correct.",
                    options=["True", "False"], model_answer="False")
    elif qtype == "short_answer":
        base.update(question_text=f"[{n + 1}] In one or two sentences, what is {topic}?",
                    model_answer=f"{topic} is ... (reference answer)")
    elif qtype == "essay":
        base.update(question_text=f"[{n + 1}] Explain {topic} and why it is useful.",
                    model_answer=f"{topic} is ... (a structured paragraph)")
    else:  # sql
        base.update(question_text=f"[{n + 1}] Write a query that lists the names of all students.",
                    model_answer="SELECT name FROM students", sql_setup=sql_ddl)
    return base


def build_content_draft(req: dict) -> dict:
    """What Role 6's generate_draft() would return for this request (as JSON)."""
    types = req["question_types"]
    n = int(req["num_questions"])
    ddl = req.get("sql_schema_ddl")
    qs = [_question(types[i % len(types)], req["topic"], float(req["points_per_question"]),
                    req["difficulty"], i, ddl) for i in range(n)]
    warnings = []
    if n >= 8:  # let the review screen show a warning sometimes
        qs = qs[:-1]
        warnings.append(f"Only {len(qs)} of {n} questions passed validation.")
    return {
        "status": "draft", "course_id": req["course_id"], "title": f"{req['topic']}",
        "content_type": req["content_type"], "topic": req["topic"], "difficulty": req["difficulty"],
        "requested_questions": n, "questions": qs, "warnings": warnings,
        "generated_at": _now(), "request": copy.deepcopy(req),
        "total_points": sum(q["points"] for q in qs),
    }


def build_presentation_draft(req: dict) -> dict:
    n = int(req["num_slides"])
    slides = []
    for i in range(n):
        slides.append({
            "title": f"{req['topic']}: part {i + 1}",
            "bullets": [f"Key idea {i + 1}.1 about {req['topic']}", f"Key idea {i + 1}.2"],
            "speaker_notes": "Explain this slide in 2-3 sentences.",
            "sources": [copy.deepcopy(SOURCES[i % len(SOURCES)])],
            "id": "s_" + uuid.uuid4().hex[:8], "number": i + 1,
        })
    return {"status": "draft", "course_id": req["course_id"], "title": req["topic"],
            "topic": req["topic"], "requested_slides": n, "slides": slides, "warnings": [],
            "generated_at": _now(), "request": copy.deepcopy(req)}
