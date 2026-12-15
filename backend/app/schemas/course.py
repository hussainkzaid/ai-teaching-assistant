from pydantic import BaseModel, ConfigDict


class CourseCreate(BaseModel):
    name: str
    code: str


class Course(CourseCreate):
    id: int

    model_config = ConfigDict(from_attributes=True)