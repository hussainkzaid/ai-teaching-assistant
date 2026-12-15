"""Course routes

Owner: Role 3 - Backend / API
Does: Courses the user belongs to, and each course's SQL practice tables.

    GET  /courses                          -> [{id, code, name, role}]
    POST /courses {code, name}             (doctor) creates a course and joins it as doctor
    GET  /courses/{id}/sql-schema          -> {ddl}   CREATE TABLE statements of the course SQL tables
    GET  /courses/{id}/sql-datasets        (doctor/TA) -> [{id, name, created_at}]
    POST /courses/{id}/sql-datasets {name, setup_sql}  (doctor/TA) tables + rows for SQL questions
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import check_course_access, get_current_user, get_db, require_doctor, require_staff
from app.db import repository as repo
from app.db.models import User
from app.services.records import course_dataset

router = APIRouter(prefix="/courses", tags=["Courses"])


class CourseIn(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=200)


class DatasetIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    setup_sql: str = Field(min_length=10, max_length=200_000)


def course_out(course, role: str) -> dict:
    return {"id": str(course.id), "code": course.code, "name": course.name, "role": role}


@router.get("")
def my_courses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [course_out(c, role) for c, role in repo.list_user_courses(db, user.id)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_course(body: CourseIn, user: User = Depends(require_doctor), db: Session = Depends(get_db)):
    course = repo.create_course(db, body.code.strip(), body.name.strip())
    repo.add_member(db, course.id, user.id, "doctor")
    return course_out(course, "doctor")


@router.get("/{course_id}/sql-schema")
def sql_schema(course_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cid = check_course_access(db, user, course_id)
    ds = course_dataset(db, cid)
    return {"ddl": repo.get_sql_schema_ddl(ds) if ds else "", "dataset": ds.name if ds else None}


@router.get("/{course_id}/sql-datasets")
def list_datasets(course_id: str, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    cid = check_course_access(db, user, course_id, staff=True)
    return [{"id": str(d.id), "name": d.name, "created_at": d.created_at.isoformat() if d.created_at else None}
            for d in repo.list_sql_datasets(db, cid)]


@router.post("/{course_id}/sql-datasets", status_code=status.HTTP_201_CREATED)
def add_dataset(course_id: str, body: DatasetIn, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    cid = check_course_access(db, user, course_id, staff=True)
    ds = repo.create_sql_dataset(db, cid, user.id, body.name, body.setup_sql)
    return {"id": str(ds.id), "name": ds.name, "ddl": repo.get_sql_schema_ddl(ds)}
