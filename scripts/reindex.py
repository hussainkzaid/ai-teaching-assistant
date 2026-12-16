"""Index again every course file that has no chunks in the search (Gemini embeddings into Chroma).
Files that are already indexed are skipped; pass --all to index every file again (slow: the Gemini
free tier allows 100 embedding requests a minute).   Run from the project root:  python scripts/reindex.py"""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402

from langchain_chroma import Chroma  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.db.models import CourseFile  # noqa: E402
from app.rag.ingest import get_collection_name, ingest_file  # noqa: E402

ALL = "--all" in sys.argv


def indexed(course_id, file_id) -> int:
    col = Chroma(collection_name=get_collection_name(str(course_id)),
                 persist_directory=settings.CHROMA_PERSIST_DIRECTORY)._collection
    return len(col.get(where={"$and": [{"course_id": str(course_id)}, {"file_id": str(file_id)}]}, include=[])["ids"])

with db_session.get_sessionmaker()() as db:
    files = list(db.scalars(select(CourseFile).order_by(CourseFile.id)))
    for f in files:
        if not pathlib.Path(f.storage_path).is_file():
            print(f"skip  {f.id} {f.filename}: the stored file is missing")
            continue
        have = indexed(f.course_id, f.id)
        if have and not ALL:
            if f.status != "ready" or f.chunks != have:
                f.status, f.chunks, f.error = "ready", have, None
            print(f"skip  {f.id} {f.filename}: already indexed ({have} chunks)")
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
