"""Course file routes

Owner: Role 3 - Backend / API
Does: Upload course files, then hand them to ingestion (Role 5) in the background.

    GET    /courses/{id}/files            -> [{id, course_id, name, size, status, chunks, error}]
    POST   /files   multipart: course_id + file   (doctor/TA)
    DELETE /files/{id}                             (doctor/TA)

status: uploaded -> processing -> ready | failed
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.core.deps import check_course_access, get_current_user, get_db, require_staff
from app.db import repository as repo
from app.db.models import CourseFile, User
from app.db.session import get_sessionmaker
from app.services import file_storage
from app.services.records import not_found

router = APIRouter(tags=["Files"])
log = logging.getLogger(__name__)


def file_out(f: CourseFile) -> dict:
    return {"id": str(f.id), "course_id": str(f.course_id), "name": f.filename, "size": f.size_bytes or 0,
            "status": f.status, "chunks": f.chunks or 0, "error": f.error}


def ingest_in_background(file_id: int, path: str, course_id: int) -> None:
    """Runs after the response with its own session. Ingestion (Role 5) is imported here, not at startup."""
    db = get_sessionmaker()()
    try:
        repo.set_file_status(db, file_id, "processing")
        db.commit()
        try:
            from app.rag.ingest import ingest_file

            result = ingest_file(path, course_id, file_id)
            chunks = int(result.get("chunks_added") or 0)
            if result.get("status") == "success" and chunks > 0:
                repo.set_file_status(db, file_id, "ready", chunks=chunks)
            else:
                repo.set_file_status(db, file_id, "failed", error="مفيش نص اتقرا من الملف.", chunks=0)
        except Exception as err:  # noqa: BLE001 - any ingest error marks the file as failed
            log.warning("Ingest failed for file %s: %s", file_id, err)
            repo.set_file_status(db, file_id, "failed", error=f"{type(err).__name__}: {err}"[:500])
        db.commit()
    except Exception:
        db.rollback()
        log.exception("Could not update status of file %s", file_id)
    finally:
        db.close()


@router.get("/courses/{course_id}/files")
def list_files(course_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cid = check_course_access(db, user, course_id)
    return [file_out(f) for f in repo.list_course_files(db, cid)]


@router.post("/files", status_code=status.HTTP_201_CREATED)
async def upload_file(
    background: BackgroundTasks,
    course_id: str = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    cid = check_course_access(db, user, course_id, staff=True)
    data = await file.read()
    path = file_storage.save(cid, file.filename or "file", data)
    f = repo.add_course_file(db, cid, user.id, file.filename or path.name, str(path),
                             mime_type=file.content_type, size_bytes=len(data))
    db.commit()  # the background task reads this row with another session
    background.add_task(ingest_in_background, f.id, str(path), cid)
    return file_out(f)


@router.delete("/files/{file_id}")
def delete_file(file_id: str, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    f = db.get(CourseFile, int(file_id)) if file_id.isdigit() else None
    if f is None:
        raise not_found("الملف")
    check_course_access(db, user, f.course_id, staff=True)
    path, course_id = f.storage_path, f.course_id
    repo.delete_course_file(db, f.id, user.id)
    file_storage.delete(path)
    try:  # remove its chunks so generation stops using it (Role 5)
        from app.rag.ingest import delete_file_chunks

        delete_file_chunks(course_id, f.id)
    except Exception as err:  # noqa: BLE001 - the file is gone either way; log and continue
        log.warning("Could not remove chunks of file %s from Chroma: %s", f.id, err)
    return {"deleted": file_id}
