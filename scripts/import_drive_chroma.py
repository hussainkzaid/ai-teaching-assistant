"""Reuse Role 5's ready-made embeddings (chroma_from_drive/, from get_drive_chroma.bat) for the course files,
so the 18 files need no Gemini calls (the free tier allows only 100 embedding requests a minute).

For every course file whose name is in the Drive collection: copy its chunks (text + embedding + page)
into the app's Chroma with the app's metadata (course_id = DB course id, file_id = DB file id, source),
then mark the file ready in the database. Stop the API first (check_all/import_drive_chroma.bat do).
Run from the project root:   python scripts/import_drive_chroma.py"""
import collections, hashlib, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import chromadb  # noqa: E402
from langchain_chroma import Chroma  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.db.models import Course, CourseFile  # noqa: E402
from app.rag.ingest import get_collection_name  # noqa: E402

SRC = ROOT / "chroma_from_drive"
COURSE_CODE = "DB101"

src = chromadb.PersistentClient(path=str(SRC)).get_collection("course_db_101")
got = src.get(include=["documents", "metadatas", "embeddings"], limit=src.count())
by_file = collections.defaultdict(list)
for i, meta in enumerate(got["metadatas"]):
    by_file[meta["source"]].append((got["documents"][i], meta, got["embeddings"][i]))
print(f"Drive collection: {src.count()} chunks in {len(by_file)} files", flush=True)

with db_session.get_sessionmaker()() as db:
    course = db.scalar(select(Course).where(Course.code == COURSE_CODE))
    cid = str(course.id)
    collection_name = get_collection_name(cid)
    store = Chroma(collection_name=collection_name, persist_directory=settings.CHROMA_PERSIST_DIRECTORY)
    col = store._collection
    for f in db.scalars(select(CourseFile).where(CourseFile.course_id == course.id)):
        rows = by_file.get(f.filename)
        if not rows:
            print(f"keep  {f.filename}: not in the Drive collection ({f.status}, {f.chunks} chunks)")
            continue
        fid = str(f.id)
        old = col.get(where={"$and": [{"course_id": cid}, {"file_id": fid}]}, include=[])["ids"]
        if old:
            col.delete(ids=old)
        rows.sort(key=lambda r: r[1].get("page", 0))
        ids, docs, metas, embs = [], [], [], []
        for idx, (doc, meta, emb) in enumerate(rows):
            page = int(meta.get("page", 1))
            raw = f"{collection_name}:{fid}:{page}:{idx}"
            ids.append(hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32])
            docs.append(doc)
            metas.append({"course_id": cid, "file_id": fid, "source": f.filename, "page": page})
            embs.append(list(emb))
        for i in range(0, len(ids), 200):
            col.upsert(ids=ids[i:i + 200], documents=docs[i:i + 200], metadatas=metas[i:i + 200],
                       embeddings=embs[i:i + 200])
        f.status, f.chunks, f.error = "ready", len(ids), None
        print(f"ok    {f.filename}: {len(ids)} chunks", flush=True)
    db.commit()
    print(f"\ncourse {COURSE_CODE}: {col.count()} chunks in the app's search")
