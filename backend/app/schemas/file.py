from datetime import datetime
from pydantic import BaseModel, ConfigDict


class FileRecord(BaseModel):
    id: int
    course_id: int
    filename: str
    stored_path: str
    status: str = "uploaded"  # uploaded -> processing -> ready | failed
    size: int = 0
    chunks: int = 0
    error: str | None = None
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
