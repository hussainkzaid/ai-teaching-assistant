from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core import security
from app.core.roles import Role
from app.db import api_repository as repository

bearer_scheme = HTTPBearer(auto_error=False)

def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    if credentials is None:
        raise _unauthorized()
    payload = security.decode_token(credentials.credentials, security.ACCESS)
    if payload is None:
        raise _unauthorized()
    user = await repository.get_user_by_id(int(payload["sub"]))
    if user is None:
        raise _unauthorized()
    return user

def require_role(*allowed: Role):
    def checker(user=Depends(get_current_user)):
        if Role(user.role) not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to do this",
            )
        return user
    return checker

STAFF = (Role.doctor, Role.ta)


async def require_course_member(course_id: int, user, staff: bool = False) -> str:
    """403 unless the user is in the course (as doctor/TA when staff=True). Call it before any
    course data or AI call. Returns the user's role in the course."""
    role = await repository.member_role(course_id, user.id)
    if role is None or (staff and role not in ("doctor", "ta")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this course",
        )
    return role


async def staff_course_ids(user) -> list[int]:
    """Courses where the user is doctor or TA."""
    courses = await repository.list_courses(user.id)
    out = []
    for c in courses:
        if await repository.member_role(c.id, user.id) in ("doctor", "ta"):
            out.append(c.id)
    return out
