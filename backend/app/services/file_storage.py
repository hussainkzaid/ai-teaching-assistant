"""File storage

Owner: Role 3 - Backend / API
Does: Save original uploaded files on disk and return their path.
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from app.core.config import settings

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".pptx"}  # what rag.ingest can read


class StorageError(ValueError):
    pass


def _safe_name(name: str) -> str:
    name = Path(name or "file").name
    stem = re.sub(r"[^\w.\- ]+", "_", Path(name).stem, flags=re.UNICODE).strip() or "file"
    return stem[:100] + Path(name).suffix.lower()


def save(course_id: int, filename: str, data: bytes) -> Path:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise StorageError(f"Allowed file types: {', '.join(sorted(ALLOWED_EXTENSIONS))}")
    if not data:
        raise StorageError("The file is empty")
    if len(data) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise StorageError(f"The file is larger than {settings.MAX_FILE_SIZE_MB} MB")
    folder = Path(settings.UPLOAD_DIR) / f"course_{course_id}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex[:12]}_{_safe_name(filename)}"
    path.write_bytes(data)
    return path


def delete(path: str | Path) -> None:
    Path(path).unlink(missing_ok=True)
