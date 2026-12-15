"""The only place the frontend talks to the backend (Role 3's FastAPI).

MOCK mode (default): everything runs in memory on fake data, so the screens
work before the API exists.   Real mode:  set  API_BASE_URL=http://localhost:8000
and  USE_MOCK=0.  The endpoint paths below are a PROPOSAL: confirm them with
Role 3 and change them here only.
"""
import copy
import os
import uuid

import requests
import streamlit as st

import mock_data

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
USE_MOCK = os.getenv("USE_MOCK", "1") != "0"
TIMEOUT = 120  # generation can take a while



# ------------------------------------------------------------------ mock AI grader (stands in for Role 7)
SHOW_PROVISIONAL_TO_STUDENT = os.getenv("SHOW_PROVISIONAL_TO_STUDENT", "0") == "1"
MANUAL_TYPES = ("short_answer", "essay", "sql")


def _words(text: str) -> set[str]:
    import re
    return {w for w in re.findall(r"\w+", (text or "").lower()) if len(w) > 2}


def mock_ai_grade(q: dict, answer: str) -> dict:
    """Fake grader with the SAME output shape we ask Role 7 for:
    {status, score, max, feedback, confidence(0..1), breakdown[{criterion, points, awarded}], graded_by}.
    status is "pending" (+ai_error) when the AI could not grade, so a human must."""
    mx = float(q["points"])
    answer = (answer or "").strip()
    if q["question_type"] == "sql":
        low = answer.lower().lstrip()
        if not low.startswith(("select", "with")):
            return {"status": "pending", "score": None, "max": mx, "ai_error": "تعذّر تنفيذ الاستعلام."}
        same = " ".join(low.split()).rstrip(";") == " ".join(q["model_answer"].lower().split()).rstrip(";")
        frac, conf = (1.0, 0.9) if same else (0.5, 0.55)
        fb = "الاستعلام مطابق للنموذجي." if same else "الاستعلام شغّال لكن نتيجته مختلفة عن المطلوب. راجع شروط WHERE والـ JOIN."
    else:
        ref, got = _words(q["model_answer"]), _words(answer)
        frac = min(1.0, len(ref & got) / max(1, len(ref))) if ref else 0.0
        conf = 0.9 if frac in (0.0,) or frac >= 0.8 else 0.6
        fb = ("إجابة كاملة تقريبًا." if frac >= 0.8 else "الإجابة ناقصة، ركّز على المفاهيم الأساسية." if frac >= 0.3
              else "الإجابة بعيدة عن المطلوب.")
    score = round(mx * frac * 4) / 4
    rub = q.get("rubric") or []
    left, breakdown = score, []
    for c in rub:
        a = min(float(c["points"]), left)
        left -= a
        breakdown.append({"criterion": c["criterion"], "points": float(c["points"]), "awarded": a})
    return {"status": "ai_graded", "score": score, "max": mx, "feedback": fb, "confidence": conf,
            "breakdown": breakdown, "graded_by": "ai"}


def _for_student(sub: dict) -> dict:
    """Hide AI-provisional grades from students (unless SHOW_PROVISIONAL_TO_STUDENT) and all grader internals."""
    out = copy.deepcopy(sub)
    for r in out["results"].values():
        if r["status"] == "ai_graded" and not SHOW_PROVISIONAL_TO_STUDENT:
            r.update(status="pending", score=None)
            r.pop("feedback", None)
        for k in ("confidence", "breakdown", "ai_error", "graded_by"):
            r.pop(k, None)
    return out


class ApiError(Exception):
    """Something the user should see (wrong password, validation error, ...)."""


@st.cache_resource
def _mock_db():
    """Shared in-memory 'database' for mock mode."""
    db = {"records": {}, "files": {}, "submissions": {}, "users": {u: dict(v) for u, v in mock_data.USERS.items()}}
    for course, name, size in [("db101", "db_lecture_2.pdf", 1_240_000), ("db101", "db_lecture_3.pdf", 860_000)]:
        fid = "f_" + uuid.uuid4().hex[:8]
        db["files"][fid] = {"id": fid, "course_id": course, "name": name, "size": size,
                            "status": "ready", "chunks": size // 2500}
    return db


def _record(kind, draft, created_by):
    return {"id": "d_" + uuid.uuid4().hex[:8], "kind": kind, "status": "pending_review",
            "draft": draft, "created_by": created_by, "reject_reason": None}


class Api:
    def __init__(self, token: str | None = None, user: dict | None = None):
        self.token, self.user = token, user or {}

    # ---------------- real mode helpers ----------------
    def _call(self, method, path, **kw):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            r = requests.request(method, API_BASE_URL + path, headers=headers, timeout=TIMEOUT, **kw)
        except requests.RequestException as err:
            raise ApiError(f"مش قادر أوصل للسيرفر ({err.__class__.__name__}).") from err
        if r.status_code >= 400:
            detail = r.json().get("detail", r.text) if r.headers.get("content-type", "").startswith("application/json") else r.text
            raise ApiError(f"{r.status_code}: {detail}")
        return r.json()

    # ---------------- auth ----------------
    @staticmethod
    def login(username: str, password: str) -> "Api":
        if USE_MOCK:
            u = _mock_db()["users"].get(username)
            if not u or u["password"] != password:
                raise ApiError("اسم المستخدم أو كلمة المرور غلط.")
            return Api(token="mock-token", user={"username": username, "role": u["role"], "name": u["name"]})
        data = Api()._call("POST", "/auth/login", json={"username": username, "password": password})
        return Api(token=data["access_token"], user=data["user"])  # user = {username, role, name}

    @staticmethod
    def signup(username: str, name: str, password: str, role: str = "student",
               invite_code: str = "") -> "Api":
        """Create an account and return it logged in. Doctor/TA need an invite code."""
        if USE_MOCK:
            users = _mock_db()["users"]
            if username in users:
                raise ApiError("اسم المستخدم ده مستخدم قبل كده، اختار غيره.")
            if role in ("doctor", "ta") and invite_code != mock_data.TEACHER_INVITE_CODE:
                raise ApiError("كود الدعوة غلط.")
            users[username] = {"password": password, "role": role, "name": name}
            return Api(token="mock-token", user={"username": username, "role": role, "name": name})
        data = Api()._call("POST", "/auth/signup", json={
            "username": username, "name": name, "password": password,
            "role": role, "invite_code": invite_code})
        return Api(token=data["access_token"], user=data["user"])

    # ---------------- courses ----------------
    def courses(self) -> list[dict]:
        return mock_data.COURSES if USE_MOCK else self._call("GET", "/courses")

    def course_sql_ddl(self, course_id: str) -> str:
        """The SQL sandbox DDL of the course (Role 7), or '' if the course has none."""
        if USE_MOCK:
            return mock_data.COURSE_SQL_DDL.get(course_id, "")
        return self._call("GET", f"/courses/{course_id}/sql-schema").get("ddl", "")

    def list_sql_datasets(self, course_id: str) -> list[dict]:
        """The course's practice SQL tables: [{id, name, created_at}]. Newest one is used for SQL questions."""
        if USE_MOCK:
            return [d for d in _mock_db().setdefault("datasets", []) if d["course_id"] == course_id]
        return self._call("GET", f"/courses/{course_id}/sql-datasets")

    def add_sql_dataset(self, course_id: str, name: str, setup_sql: str) -> dict:
        """Save CREATE TABLE + INSERT statements for the course. The backend test-runs them first."""
        if USE_MOCK:
            if "create table" not in setup_sql.lower():
                raise ApiError("السكريبت لازم يعمل جدول واحد على الأقل (CREATE TABLE).")
            ds = {"id": "ds_" + uuid.uuid4().hex[:8], "course_id": course_id, "name": name, "created_at": None}
            _mock_db().setdefault("datasets", []).append(ds)
            ddl = ";\n".join(x.strip() for x in setup_sql.split(";") if x.strip().lower().startswith("create"))
            mock_data.COURSE_SQL_DDL[course_id] = ddl + ";"
            return {**ds, "ddl": mock_data.COURSE_SQL_DDL[course_id]}
        return self._call("POST", f"/courses/{course_id}/sql-datasets",
                          json={"name": name, "setup_sql": setup_sql})

    # ---------------- content generation (Role 6) ----------------
    def generate_content(self, payload: dict) -> dict:
        """payload = ContentRequest as dict.  Returns a review record."""
        if USE_MOCK:
            rec = _record("content", mock_data.build_content_draft(payload), self.user.get("username"))
            _mock_db()["records"][rec["id"]] = rec
            return rec
        return self._call("POST", "/content/generate", json=payload)

    def generate_presentation(self, payload: dict) -> dict:
        if USE_MOCK:
            rec = _record("presentation", mock_data.build_presentation_draft(payload), self.user.get("username"))
            _mock_db()["records"][rec["id"]] = rec
            return rec
        return self._call("POST", "/content/presentation", json=payload)

    # ---------------- review ----------------
    def list_records(self, status: str | None = None) -> list[dict]:
        if USE_MOCK:
            recs = list(_mock_db()["records"].values())
            return [r for r in recs if status in (None, r["status"])][::-1]
        return self._call("GET", "/reviews", params={"status": status} if status else None)

    def save_draft(self, record_id: str, draft: dict) -> dict:
        if USE_MOCK:
            _mock_db()["records"][record_id]["draft"] = draft
            return _mock_db()["records"][record_id]
        return self._call("PUT", f"/reviews/{record_id}", json={"draft": draft})

    def approve(self, record_id: str) -> dict:
        if USE_MOCK:
            _mock_db()["records"][record_id]["status"] = "approved"
            return _mock_db()["records"][record_id]
        return self._call("POST", f"/reviews/{record_id}/approve")

    def reject(self, record_id: str, reason: str) -> dict:
        if USE_MOCK:
            rec = _mock_db()["records"][record_id]
            rec["status"], rec["reject_reason"] = "rejected", reason
            return rec
        return self._call("POST", f"/reviews/{record_id}/reject", json={"reason": reason})

    # ---------------- files (Role 5 ingests them) ----------------
    def list_files(self, course_id: str) -> list[dict]:
        if USE_MOCK:
            return [f for f in _mock_db()["files"].values() if f["course_id"] == course_id]
        return self._call("GET", f"/courses/{course_id}/files")

    def upload_file(self, course_id: str, name: str, data: bytes) -> dict:
        if USE_MOCK:
            fid = "f_" + uuid.uuid4().hex[:8]
            _mock_db()["files"][fid] = {"id": fid, "course_id": course_id, "name": name, "size": len(data),
                                        "status": "ready", "chunks": max(1, len(data) // 2500)}
            return _mock_db()["files"][fid]
        return self._call("POST", "/files", data={"course_id": course_id}, files={"file": (name, data)})

    def delete_file(self, file_id: str) -> None:
        if USE_MOCK:
            _mock_db()["files"].pop(file_id, None)
            return
        self._call("DELETE", f"/files/{file_id}")

    # ---------------- dashboard ----------------
    def stats(self) -> dict:
        """Counters for the dashboard (teacher view)."""
        if USE_MOCK:
            recs = list(_mock_db()["records"].values())
            subs = list(_mock_db()["submissions"].values())
            return {"files": len(_mock_db()["files"]),
                    "pending": sum(r["status"] == "pending_review" for r in recs),
                    "approved": sum(r["status"] == "approved" for r in recs),
                    "rejected": sum(r["status"] == "rejected" for r in recs),
                    "submissions": len(subs),
                    "to_grade": sum(any(x["status"] in ("pending", "ai_graded") for x in s["results"].values()) for s in subs)}
        return self._call("GET", "/stats")

    # ---------------- student ----------------
    @staticmethod
    def _student_view(rec: dict) -> dict:
        """What a student may see: no model answers, rubrics or SQL setup."""
        out = copy.deepcopy(rec)
        if out["kind"] == "content":
            for q in out["draft"]["questions"]:
                for hidden in ("model_answer", "rubric", "sql_setup", "sources"):
                    q.pop(hidden, None)
        out["draft"].pop("request", None)
        return out

    def tasks(self) -> list[dict]:
        """Approved content for students (answers hidden)."""
        if USE_MOCK:
            return [self._student_view(r) for r in _mock_db()["records"].values() if r["status"] == "approved"][::-1]
        return self._call("GET", "/tasks")

    def submit_answers(self, record_id: str, answers: dict[str, str]) -> dict:
        """answers: {question_id: answer}.  mcq / true_false are graded at once; the rest wait for grading."""
        if USE_MOCK:
            rec = _mock_db()["records"][record_id]
            results = {}
            for q in rec["draft"]["questions"]:
                given = (answers.get(q["id"]) or "").strip()
                if q["question_type"] in ("mcq", "true_false"):
                    ok = given == q["model_answer"]
                    results[q["id"]] = {"status": "graded", "score": q["points"] if ok else 0.0, "max": q["points"]}
                else:
                    results[q["id"]] = mock_ai_grade(q, given)
            sub = {"id": "s_" + uuid.uuid4().hex[:8], "record_id": record_id, "student": self.user.get("username"),
                   "student_name": self.user.get("name"), "answers": dict(answers), "results": results}
            _mock_db()["submissions"][sub["id"]] = sub
            return _for_student(sub)
        return self._call("POST", f"/tasks/{record_id}/submit", json={"answers": answers})

    # ---------------- grading (teacher) ----------------
    def list_submissions(self, record_id: str | None = None, only_pending: bool = False) -> list[dict]:
        """All student submissions (teacher view). Each has answers + per-question results."""
        if USE_MOCK:
            subs = list(_mock_db()["submissions"].values())
            if record_id:
                subs = [x for x in subs if x["record_id"] == record_id]
            if only_pending:
                subs = [x for x in subs if any(r["status"] in ("pending", "ai_graded") for r in x["results"].values())]
            return copy.deepcopy(subs)[::-1]
        return self._call("GET", "/submissions", params={"record_id": record_id, "only_pending": only_pending})

    def grade_answer(self, submission_id: str, question_id: str, score: float, feedback: str = "") -> dict:
        """Teacher gives a manual grade to one answer (short_answer / essay / sql)."""
        if USE_MOCK:
            sub = _mock_db()["submissions"][submission_id]
            r = sub["results"][question_id]
            if not 0 <= score <= r["max"]:
                raise ApiError(f"الدرجة لازم تكون بين 0 و {r['max']:g}.")
            r.update(status="graded", score=float(score), feedback=feedback.strip(), graded_by=self.user.get("username"))
            r.pop("ai_error", None)
            return sub
        return self._call("PUT", f"/submissions/{submission_id}/grade/{question_id}",
                          json={"score": score, "feedback": feedback})

    def approve_submission(self, submission_id: str, question_id: str | None = None) -> dict:
        """Accept the AI's provisional grade as final (one question, or every ai_graded one in the submission)."""
        if USE_MOCK:
            sub = _mock_db()["submissions"][submission_id]
            for qid, r in sub["results"].items():
                if r["status"] == "ai_graded" and question_id in (None, qid):
                    r.update(status="graded", approved_by=self.user.get("username"))
            return sub
        path = f"/submissions/{submission_id}/approve"
        return self._call("POST", path, json={"question_id": question_id})

    def regrade_submission(self, submission_id: str) -> dict:
        """Run the AI grader again on the answers that are not final yet."""
        if USE_MOCK:
            sub = _mock_db()["submissions"][submission_id]
            rec = _mock_db()["records"][sub["record_id"]]
            for q in rec["draft"]["questions"]:
                if q["question_type"] in MANUAL_TYPES and sub["results"][q["id"]]["status"] != "graded":
                    sub["results"][q["id"]] = mock_ai_grade(q, sub["answers"].get(q["id"], ""))
            return sub
        return self._call("POST", f"/submissions/{submission_id}/regrade")

    def my_submissions(self) -> list[dict]:
        if USE_MOCK:
            return [_for_student(s) for s in _mock_db()["submissions"].values()
                    if s["student"] == self.user.get("username")][::-1]
        return self._call("GET", "/submissions/me")
