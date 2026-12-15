"""Real run against the running API (localhost:8000): real Groq model and real Gemini embeddings.
Makes a small lecture PDF, uploads it, generates a quiz, submits as a student, and grades."""
import time, sys, requests, fitz, pathlib
B = "http://localhost:8000/api"
def ok(r, code=200):
    if r.status_code != code:
        print("FAIL", r.request.method, r.url, r.status_code, r.text[:500], flush=True); sys.exit(1)
    return r.json() if r.content else None
def login(email):
    return {"Authorization": "Bearer " + ok(requests.post(B+"/auth/login", json={"email": email, "password": "Passw0rd!"}))["access_token"]}
H = login("doctor@demo-uni.edu"); S = login("student1@demo-uni.edu")
course = ok(requests.get(B+"/courses/", headers=H))[0]; cid = course["id"]; print("course:", course, flush=True)
pdf = pathlib.Path(__file__).resolve().parents[1] / "uploads" / "lecture_keys.pdf"; pdf.parent.mkdir(exist_ok=True)
doc = fitz.open()
for title, text in [
    ("Keys", "A primary key is a column, or a set of columns, that uniquely identifies each row in a table. It cannot be NULL and must be unique."),
    ("Foreign keys", "A foreign key is a column in one table that refers to the primary key of another table. It keeps referential integrity between the two tables."),
    ("Normalization", "Normalization organizes tables to reduce redundancy. First normal form requires atomic values. Second normal form removes partial dependencies on a composite key.")]:
    p = doc.new_page(); p.insert_text((72, 72), title, fontsize=18); p.insert_textbox(fitz.Rect(72, 100, 520, 700), text, fontsize=12)
doc.save(pdf)
f = ok(requests.post(B+"/files/upload", headers=H, data={"course_id": str(cid)}, files={"file": ("lecture_keys.pdf", pdf.read_bytes(), "application/pdf")}), 201)
for _ in range(60):
    st = [x for x in ok(requests.get(B+f"/files/course/{cid}", headers=H)) if x["id"] == f["id"]][0]
    if st["status"] in ("ready", "failed"): break
    time.sleep(2)
print("file:", st["status"], "chunks:", st["chunks"], st["error"] or "", flush=True)
t0 = time.time()
c = ok(requests.post(B+"/content/generate", headers=H, json={"course_id": cid, "content_type": "quiz", "topic": "primary and foreign keys",
        "difficulty": "easy", "num_questions": 3, "question_types": ["mcq", "short_answer"], "points_per_question": 2}), 201)
print(f"generated in {time.time()-t0:.0f}s:", c["body"]["title"], "| warnings:", c["body"].get("warnings"), flush=True)
for q in c["body"]["questions"]:
    print(" -", q["question_type"], "|", q["question_text"][:90], "| answer:", q["model_answer"][:60], "| source:", [ (s.get("file_name"), s.get("page")) for s in q["sources"]], flush=True)
ok(requests.post(B+f"/reviews/{c['id']}/approve", headers=H, json={"comment": "ok"}))
qs = ok(requests.get(B+"/content/published", headers=S))["content"]
mine = [x for x in qs if x["id"] == c["id"]][0]["body"]["questions"]
ans = []
for q in mine:
    a = q["options"][0] if q["question_type"] == "mcq" else "It uniquely identifies each row and cannot be null."
    ans.append({"question_id": q["id"], "answer": a})
sub = ok(requests.post(B+"/submissions/", headers=S, json={"content_id": c["id"], "answers": ans}), 201)
print("submitted:", {k: v["status"] for k, v in sub["results"].items()}, flush=True)
t0 = time.time()
g = ok(requests.post(B+f"/grading/{sub['id']}/propose", headers=H))
print(f"AI grade in {time.time()-t0:.0f}s:", g["proposed_score"], "|", (g["proposed_feedback"] or "")[:200].replace("\n", " / "), flush=True)
done = ok(requests.post(B+f"/grading/{sub['id']}/accept", headers=H, json={}))
print("final:", done["status"], done["total"], "/", done["max_total"], flush=True)
print("SMOKE OK", flush=True)
