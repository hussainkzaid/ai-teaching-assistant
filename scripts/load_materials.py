"""Get the course files (Role 5's Drive folder "data") and add them to the course through the API.

Run from the project root with the API running:   python scripts/load_materials.py
- downloads each file into course_materials/ (skips files already there)
- uploads every file the course does not have yet (by name) as the doctor, then waits until it is indexed
Safe to run again: nothing is uploaded twice."""
import pathlib, sys, time

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEST = ROOT / "course_materials"
API = "http://localhost:8000/api"
EMAIL, PASSWORD = "doctor@demo-uni.edu", "Passw0rd!"
COURSE_CODE = "DB101"

# Drive folder "feature/rag/data" (shared by Ahmed Moataz): file name -> Drive file id
FILES = {
    "ch4.pptx": "1dEVXhiYohyyE10qby8Zb7fsR3p3H-gbG",
    "ch6_m.docx": "1S8RoB-bTDfW_DyPLu8Gwmkf1MPaw1Prh",
    "database_book.pdf": "1IfvKlfoOQ_E6HokYqjZ7FUuIYWttttYR",
    "Database_Design_2nd_Edition.pdf": "16tZiLDmJhb3Inr4aWN3M4JKHL_l-NdTe",
    "lang_aggfunc.pdf": "1zPTv9kECCoI1JmO4zZkMTyeAk4nnFf1K",
    "lang_corefunc.pdf": "1jXvPbIgEpY7XqE-tquUvek_vEmRLfhFb",
    "lang_createtable.pdf": "1NeYM1DoZHm7fbMxD4UhvmwZSEa49a5WX",
    "lang_datefunc.pdf": "1sFMydiEdMDJZZpLWxLPGEO_wS5KczCJ7",
    "lang_delete.pdf": "11MKP5NvTSgsuf2Jw0OO_U6wxm6dSnfne",
    "lang_insert.pdf": "1iugqL8O6WKldaR6pxn5AnXrKGXxwOMt5",
    "lang_select.pdf": "14PgAnFEwXUuVfQo7eaIoXNc4TytHbvOI",
    "lang_update.pdf": "11dugJqCa2zQ01rWimGsaXrivgLB4k6Gr",
    "postgres_sql_examples.pdf": "1b3lxEVuMD7dB66Ilp10jCe_GfmnM4VV6",
    "tutorial-fk.pdf": "1529gBAgt1GVCtXm_azA2fdjxUsjceQQB",
    "tutorial-populate.pdf": "12gPPd3Qzq1JOUYtuBwDuVg7G4cMWaMj0",
    "tutorial-table.pdf": "1hU9vCycwxPGyUJUfI8G_0RV0ejP_frtR",
    "tutorial-transactions.pdf": "1QaslRFsRqeo-cJgCGJ1xSQUFm9sKK7eY",
    "tutorial-views.pdf": "1EHOxYkVnbaxx664jqdr9r4ZB0grv66V2",
}


def download(name: str, file_id: str) -> pathlib.Path:
    path = DEST / name
    if path.is_file() and path.stat().st_size > 0:
        return path
    r = requests.get("https://drive.usercontent.google.com/download",
                     params={"id": file_id, "export": "download", "confirm": "t"}, timeout=300)
    r.raise_for_status()
    if r.headers.get("content-type", "").startswith("text/html"):
        raise RuntimeError("Drive returned a web page, not the file (is the file shared by link?)")
    path.write_bytes(r.content)
    return path


def main() -> int:
    DEST.mkdir(exist_ok=True)
    for name, fid in FILES.items():
        try:
            p = download(name, fid)
            print(f"have  {name}  ({p.stat().st_size // 1024} KB)", flush=True)
        except Exception as err:  # noqa: BLE001
            print(f"FAIL  download {name}: {err}", flush=True)

    tok = requests.post(f"{API}/auth/login", json={"email": EMAIL, "password": PASSWORD}, timeout=30)
    tok.raise_for_status()
    h = {"Authorization": "Bearer " + tok.json()["access_token"]}
    courses = requests.get(f"{API}/courses/", headers=h, timeout=30).json()
    course = next((c for c in courses if c.get("code") == COURSE_CODE), courses[0])
    cid = course["id"]
    have = {f["filename"]: f for f in requests.get(f"{API}/files/course/{cid}", headers=h, timeout=30).json()}

    waiting = []
    for name in FILES:
        path = DEST / name
        if not path.is_file():
            continue
        old = have.get(name)
        if old and old["status"] in ("ready", "processing", "uploaded"):
            print(f"skip  {name}: already in the course ({old['status']})", flush=True)
            continue
        if old:  # failed before: remove it and upload again
            requests.delete(f"{API}/files/{old['id']}", headers=h, timeout=60)
        r = requests.post(f"{API}/files/upload", headers=h, data={"course_id": str(cid)},
                          files={"file": (name, path.read_bytes())}, timeout=300)
        if r.status_code != 201:
            print(f"FAIL  upload {name}: {r.status_code} {r.text[:300]}", flush=True)
            continue
        print(f"sent  {name}", flush=True)
        waiting.append(r.json()["id"])

    failed = 0
    deadline = time.time() + 40 * 60
    while waiting and time.time() < deadline:
        time.sleep(5)
        files = {f["id"]: f for f in requests.get(f"{API}/files/course/{cid}", headers=h, timeout=30).json()}
        for fid in list(waiting):
            f = files.get(fid)
            if f and f["status"] in ("ready", "failed"):
                waiting.remove(fid)
                failed += f["status"] == "failed"
                print(f"{f['status']:<5} {f['filename']}: {f.get('chunks', 0)} chunks {f.get('error') or ''}", flush=True)
    files = requests.get(f"{API}/files/course/{cid}", headers=h, timeout=30).json()
    print(f"\ncourse {course.get('code')}: {sum(f['status'] == 'ready' for f in files)} files ready, "
          f"{sum(f.get('chunks', 0) for f in files)} chunks; still indexing: {len(waiting)}; failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
