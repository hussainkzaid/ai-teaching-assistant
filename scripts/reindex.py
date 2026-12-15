"""Index every course file again (Gemini embeddings into Chroma). Use it if search lost a file's chunks,
or after changing the embedding model.   Run from the project root:  python scripts/reindex.py"""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402

from app.db import session as db_session  # noqa: E402
from app.db.models import CourseFile  # noqa: E402
from app.rag.ingest import ingest_file  # noqa: E402

with db_session.get_sessionmaker()() as db:
    files = list(db.scalars(select(CourseFile).order_by(CourseFile.id)))
    for f in files:
        if not pathlib.Path(f.storage_path).is_file():
            print(f"skip  {f.id} {f.filename}: the stored file is missing")
            continue
        try:
            out = ingest_file(f.storage_path, f.course_id, f.id)
            f.status, f.chunks, f.error = "ready", out["chunks_added"], None
            print(f"ok    {f.id} {f.filename}: {f.chunks} chunks")
        except Exception as err:  # noqa: BLE001
            f.status, f.error = "failed", str(err)[:500]
            print(f"FAIL  {f.id} {f.filename}: {err}")
    db.commit()
print("done")
