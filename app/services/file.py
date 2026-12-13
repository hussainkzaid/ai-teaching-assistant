from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from fastapi import UploadFile

from app.schemas.file import FileRecord

UPLOAD_DIR = Path("storage/uploads")
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".pptx"}
MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024  

# مخزن مؤقت لحد ربط قاعدة البيانات (repository) والـ RAG ingest()
_MOCK_FILES: list[FileRecord] = []
_MOCK_VALID_COURSES: set[int] = {1}


class CourseNotFoundError(Exception):
    """Raised when the target course does not exist."""

class FileValidationError(Exception):
    """Raised when the uploaded file fails validation checks."""

async def save_and_ingest(course_id: int, file: UploadFile) -> FileRecord:
    if course_id not in _MOCK_VALID_COURSES:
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
        raise FileValidationError("File size exceeds the 20 MB limit.")
    course_dir = UPLOAD_DIR / f"course_{course_id}"
    course_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid4().hex}_{original_name}"
    stored_path = course_dir / stored_name
    stored_path.write_bytes(content)

    # Connect  RAG
    record = FileRecord(
        id=len(_MOCK_FILES) + 1,
        course_id=course_id,
        filename=original_name,
        stored_path=str(stored_path),
        status="ingested_mock",
        created_at=datetime.now(timezone.utc),
    )
    _MOCK_FILES.append(record)
    return record


def list_files(course_id: int) -> list[FileRecord]:
    if course_id not in _MOCK_VALID_COURSES:
        raise CourseNotFoundError(f"Course {course_id} not found")
    return [item for item in _MOCK_FILES if item.course_id == course_id]