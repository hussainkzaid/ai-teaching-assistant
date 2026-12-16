"""Full check of the running app (API on :8000) through the frontend's own client, then every page per role.

Run from the project root with the API running:   python scripts/full_check.py
Uses the real model (Groq) and real embeddings (Gemini). Writes a PASS/FAIL line per step."""
import os, sys, time, traceback, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
os.environ["USE_MOCK"] = "0"
os.environ.setdefault("API_BASE_URL", "http://localhost:8000")
sys.path.insert(0, str(ROOT / "frontend"))

from api_client import Api, ApiError  # noqa: E402

RESULTS = []
PW = "Passw0rd!"


def step(name, fn, *a, **kw):
    t0 = time.time()
    try:
        out = fn(*a, **kw)
        RESULTS.append(("PASS", name, ""))
        print(f"PASS  {name}  ({time.time() - t0:.1f}s)", flush=True)
        return out
    except Exception as err:  # noqa: BLE001
        tb = traceback.format_exc(limit=6)
        RESULTS.append(("FAIL", name, f"{err.__class__.__name__}: {err}"))
        print(f"FAIL  {name}  {err.__class__.__name__}: {err}\n{tb}", flush=True)
        return None


def wait_ready(api, cid, fid):
    for _ in range(90):
        f = [x for x in api.list_files(cid) if x["id"] == fid][0]
        if f["status"] in ("ready", "failed"):
            break
        time.sleep(2)
    assert f["status"] == "ready", f"file status {f['status']}: {f.get('error')}"
    assert f["chunks"] > 0, "no chunks"
    return f


def make_pdf():
    import fitz
    p = ROOT / "uploads" / "full_check_lecture.pdf"
    p.parent.mkdir(exist_ok=True)
    doc = fitz.open()
    for title, text in [
        ("Primary keys", "A primary key uniquely identifies each row in a table. It cannot be NULL and must be unique."),
        ("Foreign keys", "A foreign key in one table refers to the primary key of another table and keeps referential integrity."),
        ("SQL SELECT", "SELECT picks columns, WHERE filters rows, GROUP BY groups rows, and ORDER BY sorts the result."),
        ("Normalization", "First normal form needs atomic values. Second normal form removes partial dependencies on a composite key.")]:
        pg = doc.new_page()
        pg.insert_text((72, 72), title, fontsize=18)
        pg.insert_textbox(fitz.Rect(72, 100, 520, 700), text, fontsize=12)
    doc.save(p)
    return p.read_bytes()


SQL_SETUP = """CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT, dept TEXT, gpa REAL);
INSERT INTO students VALUES (1,'Sara','CS',3.6),(2,'Omar','IS',2.9),(3,'Mona','CS',3.1),(4,'Ali','IT',3.8);"""

PAGES_ONLY = os.getenv("PAGES_ONLY") == "1"   # skip the (slow) API flow, only check the pages
# ------------------------------------------------------------------ API flow through the frontend client
doc = step("login doctor", Api.login, "doctor@demo-uni.edu", PW)
ta = step("login ta", Api.login, "ta@demo-uni.edu", PW)
stu = step("login student1", Api.login, "student1@demo-uni.edu", PW)

def _wrong():
    try:
        Api.login("doctor@demo-uni.edu", "wrong-pass")
    except ApiError:
        return
    raise AssertionError("wrong password was accepted")


step("wrong password is refused", _wrong)
if not (doc and stu):
    print("cannot continue without logins"); sys.exit(1)

courses = step("courses (doctor)", doc.courses)
cid = courses[0]["id"]
step("courses (student)", stu.courses)
step("stats", doc.stats)
step("list sql datasets", doc.list_sql_datasets, cid)
step("add sql dataset", doc.add_sql_dataset, cid, f"students {int(time.time())}", SQL_SETUP)
step("sql ddl", lambda: (lambda d: d if "CREATE TABLE" in d.upper() else (_ for _ in ()).throw(AssertionError(d)))(doc.course_sql_ddl(cid)))


def _bad_sql():
    try:
        doc.add_sql_dataset(cid, "broken", "CREATE TABLE x (a INT; INSERT nonsense")
    except ApiError:
        return
    raise AssertionError("broken SQL was accepted")


step("broken sql dataset is refused", _bad_sql)

up = step("upload pdf", doc.upload_file, cid, "full_check_lecture.pdf", make_pdf())
if up:
    step("ingest ready", wait_ready, doc, cid, up["id"])
def _txt_refused():
    try:
        doc.upload_file(cid, "notes.txt", b"plain text")
    except ApiError:
        return
    raise AssertionError(".txt was accepted")


step("unsupported file type is refused", _txt_refused)

quiz = step("generate quiz (mcq, tf, short, essay)", doc.generate_content, {
    "course_id": cid, "topic": "primary and foreign keys", "content_type": "quiz", "difficulty": "easy",
    "num_questions": 4, "question_types": ["mcq", "true_false", "short_answer", "essay"],
    "points_per_question": 2.0, "language": "en"})
sqlq = step("generate assignment (sql)", doc.generate_content, {
    "course_id": cid, "topic": "SELECT with WHERE and ORDER BY", "content_type": "assignment", "difficulty": "medium",
    "num_questions": 2, "question_types": ["sql"], "points_per_question": 3.0, "language": "en"})
arq = step("generate exam (arabic)", doc.generate_content, {
    "course_id": cid, "topic": "المفتاح الأساسي", "content_type": "exam", "difficulty": "medium",
    "num_questions": 3, "question_types": ["mcq", "short_answer"], "points_per_question": 2.0, "language": "ar"})
pres = step("generate presentation", doc.generate_presentation,
            {"course_id": cid, "topic": "keys in relational databases", "num_slides": 4, "language": "en"})

for rec in (quiz, sqlq, arq):
    if rec:
        qs = rec["draft"].get("questions", [])
        step(f"draft {rec['id']} has questions", lambda q=qs: None if q else (_ for _ in ()).throw(AssertionError("0 questions")))

step("list records (all)", doc.list_records)
step("list records (pending)", doc.list_records, "pending_review")
if quiz:
    d = dict(quiz["draft"]); d["title"] = (d.get("title") or "") + " (edited)"
    step("save draft edit", doc.save_draft, quiz["id"], d)
    step("approve quiz", doc.approve, quiz["id"])
if sqlq:
    step("approve sql (by TA)", (ta or doc).approve, sqlq["id"])
if arq:
    step("reject arabic exam", doc.reject, arq["id"], "needs more questions")
if pres:
    step("approve presentation", doc.approve, pres["id"])


def _student_cannot(fn, *a):
    try:
        fn(*a)
    except ApiError:
        return
    raise AssertionError("student was allowed")


step("student cannot approve", _student_cannot, stu.approve, quiz["id"] if quiz else "a1")
step("student cannot list submissions", _student_cannot, stu.list_submissions)

tasks = step("student tasks", stu.tasks) or []
ids = {t["id"] for t in tasks}
step("tasks show approved, hide rejected", lambda: None if (not quiz or quiz["id"] in ids) and (not arq or arq["id"] not in ids)
     else (_ for _ in ()).throw(AssertionError(f"tasks={ids}")))


def _no_answers():
    for t in tasks:
        for q in t["draft"].get("questions", []):
            for k in ("model_answer", "rubric", "sql_setup"):
                if q.get(k):
                    raise AssertionError(f"{t['id']} leaks {k}")


step("student view hides answers", _no_answers)


def answers_for(rec):
    out = {}
    for q in rec["draft"]["questions"]:
        t = q["question_type"]
        if t == "mcq":
            out[q["id"]] = (q.get("options") or ["A"])[0]
        elif t == "true_false":
            out[q["id"]] = "True"
        elif t == "sql":
            out[q["id"]] = "SELECT name FROM students WHERE gpa > 3 ORDER BY gpa DESC;"
        else:
            out[q["id"]] = "A primary key uniquely identifies each row and cannot be NULL; a foreign key refers to it."
    return out


subs = []
for rec in (quiz, sqlq):
    task = next((t for t in tasks if rec and t["id"] == rec["id"]), None)
    if task:
        s = step(f"submit {rec['id']}", stu.submit_answers, task["id"], answers_for(task))
        if s:
            subs.append(s)
        step(f"second submit of {rec['id']} refused", _student_cannot, stu.submit_answers, task["id"], answers_for(task))

time.sleep(3)
step("my submissions", stu.my_submissions)
allsubs = step("list submissions", doc.list_submissions) or []
step("list pending submissions", doc.list_submissions, None, True)
for s in allsubs[:2]:
    sid = s["id"]
    step(f"regrade {sid}", doc.regrade_submission, sid)
    pend = [q for q, r in s["results"].items() if r.get("status") in ("pending", "ai_graded")]
    if pend:
        step(f"manual grade {sid}/{pend[0]}", doc.grade_answer, sid, pend[0], 1.0, "ok")
    step(f"accept AI grades {sid}", doc.approve_submission, sid)
step("my submissions after grading", stu.my_submissions)
step("stats after", doc.stats)
if up:
    step("delete file", doc.delete_file, up["id"])
step("the course's other files are still searchable", doc.generate_content, {
    "course_id": cid, "topic": "primary key", "content_type": "quiz", "difficulty": "easy",
    "num_questions": 2, "question_types": ["mcq"], "points_per_question": 1.0, "language": "en"})

# ------------------------------------------------------------------ every page, per role (Streamlit AppTest)
from streamlit.testing.v1 import AppTest  # noqa: E402

os.chdir(ROOT / "frontend")
PAGES = ["pages/1_Dashboard.py", "pages/2_Upload_Files.py", "pages/3_Create_Content.py", "pages/4_Review.py",
         "pages/5_Student_Tasks.py", "pages/6_Grade_Submissions.py", "auth_pages/login.py", "auth_pages/signup.py"]


ALLOWED = {"pages/1_Dashboard.py": "doctor ta student", "pages/2_Upload_Files.py": "doctor ta",
           "pages/3_Create_Content.py": "doctor ta", "pages/4_Review.py": "doctor ta",
           "pages/5_Student_Tasks.py": "student", "pages/6_Grade_Submissions.py": "doctor ta"}
from ui import TEXT  # noqa: E402
DENIED = TEXT["ar"]["unauthorized"]  # the page guard's message (Arabic is the default language)


def run_page(path, api, state=None):
    at = AppTest.from_file(str(ROOT / "frontend" / path), default_timeout=120)
    if api is not None:
        at.session_state["api"] = api
    for k, v in (state or {}).items():
        at.session_state[k] = v
    at.run()
    if api is not None and path in ALLOWED and api.user["role"] not in ALLOWED[path].split():
        assert [e.value for e in at.error] == [DENIED], "a page that is not allowed for this role was shown"
        return at
    if at.exception:
        raise AssertionError(" | ".join(str(e.message) + " " + "".join(e.stack_trace[-3:]) for e in at.exception))
    errs = [e.value for e in at.error]
    if errs:
        raise AssertionError("st.error: " + " | ".join(map(str, errs)))
    return at


for who, api in (("doctor", doc), ("ta", ta), ("student", stu)):
    for p in PAGES:
        if p.startswith("auth_pages") and who != "doctor":
            continue
        step(f"page {p} as {who}", run_page, p, None if p.startswith("auth_pages") else api)

step("router app.py logged out", run_page, "app.py", None)
step("router app.py as doctor", run_page, "app.py", doc)

# a few clicks on the pages that act on data
def click_review():
    at = run_page("pages/4_Review.py", doc)
    btns = [b for b in at.main.button]  # main area only: the sidebar has the language and logout buttons
    if btns:
        btns[0].click().run()
        if at.exception:
            raise AssertionError(str(at.exception[0].message))
    return len(btns)


step("review page: click first button", click_review)
for name, rec in (("quiz", quiz), ("sql", sqlq), ("presentation", pres)):
    if rec:
        key = "last_presentation" if rec["kind"] == "presentation" else "last_record"
        step(f"create page shows the new {name}", run_page, "pages/3_Create_Content.py", doc, {key: rec})
if quiz:
    step("student solves a task (page)", run_page, "pages/5_Student_Tasks.py", Api.login("student2@demo-uni.edu", PW),
         {"task_id": quiz["id"]})


def click_grade():
    at = run_page("pages/6_Grade_Submissions.py", doc)
    if at.main.button:
        at.main.button[0].click().run()
        if at.exception:
            raise AssertionError(str(at.exception[0].message))


step("grading page: click first button", click_grade)


def login_page():
    at = AppTest.from_file(str(ROOT / "frontend" / "auth_pages" / "login.py"), default_timeout=60)
    at.run()
    at.text_input[0].input("student1@demo-uni.edu")
    at.text_input[1].input(PW)
    submit = at.get("form_submit_button")  # the first plain button is the language switch
    (submit[0] if submit else at.button[-1]).click().run()
    if at.exception:
        raise AssertionError(str(at.exception[0].message))
    assert "api" in at.session_state, "login did not set the session"


step("login page logs in", login_page)

fails = [r for r in RESULTS if r[0] == "FAIL"]
print(f"\n==== {len(RESULTS) - len(fails)} passed, {len(fails)} failed ====")
for _, n, e in fails:
    print("FAIL:", n, "->", e)
