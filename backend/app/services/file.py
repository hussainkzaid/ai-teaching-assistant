import asyncio
import logging
from pathlib import Path
from uuid import uuid4
from fastapi import UploadFile

from app.core.config import settings
from app.db import api_repository as repository

log = logging.getLogger(__name__)

UPLOAD_DIR = Path(settings.upload_dir)  # from .env (UPLOAD_DIR), relative to the repo root
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".pptx"}
MAX_FILE_SIZE_BYTES = settings.max_upload_mb * 1024 * 1024

class CourseNotFoundError(Exception):
    "Raised when the target course does not exist."

class FileValidationError(Exception):
    "Raised when the uploaded file fails validation checks."

class FileNotFoundError_(Exception):
    "Raised when the file does not exist."

async def save(course_id: int, file: UploadFile, user_id: int):
    """Validate and store the file, and add it to the database with status "uploaded".
    Ingestion runs afterwards with ingest(...) as a background task."""
    if await repository.get_course(course_id) is None:
        raise CourseNotFoundError(f"Course {course_id} not found")
    original_name = Path(file.filename or "").name
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise FileValidationError(f"Unsupported file extension '{ext}'. Allowed: {allowed}")
    content = await file.read()
    if not content:
        raise FileValidationError("File is empty.")
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise FileValidationError(f"File size exceeds the {settings.max_upload_mb} MB limit.")
    # own folder per upload, so the stored file keeps its real name (ingest uses it as the source name)
    file_dir = UPLOAD_DIR / f"course_{course_id}" / uuid4().hex
    file_dir.mkdir(parents=True, exist_ok=True)
    stored_path = file_dir / original_name
    stored_path.write_bytes(content)
    return await repository.add_file(course_id, user_id, original_name, str(stored_path),
                                     file.content_type, len(content))

async def ingest(file_id: int, stored_path: str, course_id: int) -> None:
    """Background task: Role 5's ingest_file (waits between batches), then ready / failed."""
    await repository.set_file_status(file_id, "processing")
    try:
        from app.rag.ingest import ingest_file

        result = await asyncio.to_thread(ingest_file, stored_path, course_id, file_id)
        chunks = int(result.get("chunks_added") or 0)
        if result.get("status") == "success" and chunks > 0:
            await repository.set_file_status(file_id, "ready", chunks=chunks)
        else:
            await repository.set_file_status(file_id, "failed", error=result.get("message") or "No text found", chunks=0)
    except Exception as err:  # any ingest error marks the file as failed
        log.warning("Ingest failed for file %s: %s", file_id, err)
        await repository.set_file_status(file_id, "failed", error=f"{type(err).__name__}: {err}"[:500])

async def list_files(course_id: int):
  if await repository.get_course(course_id) is None:
    raise CourseNotFoundError(f"Course {course_id} not found")
  return await repository.list_files(course_id)

async def get_file(file_id: int):
  f = await repository.get_file(file_id)
  if f is None:
    raise FileNotFoundError_(f"File {file_id} not found")
  return f

async def delete_file(file_id: int, user_id: int) -> None:
  """Delete the row, the stored file and its chunks in Chroma (Role 5)."""
  f = await repository.delete_file(file_id, user_id)
  if f is None:
    raise FileNotFoundError_(f"File {file_id} not found")
  try:
    Path(f.stored_path).unlink(missing_ok=True)
  except OSError as err:  # Windows: still open by ingestion; the row and chunks are removed anyway
    log.warning("Could not delete stored file %s: %s", f.stored_path, err)
  try:
    from app.rag.ingest import delete_file_chunks

    await asyncio.to_thread(delete_file_chunks, f.course_id, file_id)
  except Exception as err:
    log.warning("Could not remove chunks of file %s: %s", file_id, err)
