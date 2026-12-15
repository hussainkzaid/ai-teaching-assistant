"""FastAPI dependencies

Owner: Role 3 - Backend / API
Does: Current user, role checks, course access checks.
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db import repository as repo
from app.db.models import User
from app.db.session import get_session

STAFF_ROLES = ("doctor", "ta")

_bearer = HTTPBearer(auto_error=False)


def get_db(db: Session = Depends(get_session)) -> Session:
    """One session per request: committed at the end, rolled back on error."""
    return db


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    user_id = decode_token(creds.credentials) if creds else None
    user = repo.get_user(db, user_id) if user_id else None
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "سجّل الدخول من جديد.",
                            headers={"WWW-Authenticate": "Bearer"})
    return user


def require_staff(user: User = Depends(get_current_user)) -> User:
    if user.role not in STAFF_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "الصفحة دي للدكتور والمعيد بس.")
    return user


def require_student(user: User = Depends(get_current_user)) -> User:
    if user.role != "student":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "الصفحة دي للطلاب بس.")
    return user


def require_doctor(user: User = Depends(get_current_user)) -> User:
    if user.role != "doctor":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "الدكتور بس هو اللي يقدر يعمل كده.")
    return user


def parse_course_id(course_id: str | int) -> int:
    try:
        return int(course_id)
    except (TypeError, ValueError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "المادة مش موجودة.") from None


def check_course_access(db: Session, user: User, course_id: str | int, staff: bool = False) -> int:
    """Raise 403 unless the user is a member of the course (doctor/TA only when staff=True).
    Called before any AI or data call on a course."""
    cid = parse_course_id(course_id)
    role = repo.get_member_role(db, cid, user.id)
    if role is None or (staff and role not in STAFF_ROLES):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "انت مش مسجّل في المادة دي.")
    return cid
