from datetime import datetime
from pydantic import BaseModel


class FileRecord(BaseModel):
    id: int
    course_id: int
    filename: str
    stored_path: str
    status: str = "uploaded"
    created_at: datetime | None = None