from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CourseCreate(BaseModel):
    name: str
    code: str


class Course(CourseCreate):
    id: int

    model_config = ConfigDict(from_attributes=True)

class SqlDatasetCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    setup_sql: str = Field(min_length=10, max_length=200_000)  # CREATE TABLE ... ; INSERT INTO ... ;


class SqlDataset(BaseModel):
    id: int
    name: str
    created_at: datetime | None = None
    ddl: str | None = None

    model_config = ConfigDict(from_attributes=True)


class SqlSchema(BaseModel):
    ddl: str
    dataset: str | None = None

    model_config = ConfigDict(from_attributes=True)
