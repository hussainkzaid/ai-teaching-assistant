"""Auth routes

Owner: Role 3 - Backend / API
Does: Sign up, log in, current user.

    POST /auth/login   {username, password}                          -> {access_token, token_type, user}
    POST /auth/signup  {username, name, password, role, invite_code} -> same as login
    GET  /auth/me                                                    -> user
user = {username, role, name}
"""

from __future__ import annotations

import hmac
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user, get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.db import repository as repo
from app.db.models import User

router = APIRouter(prefix="/auth", tags=["Auth"])


class LoginIn(BaseModel):
    username: str
    password: str


class SignupIn(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.\-]+$")
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    role: Literal["student", "ta", "doctor"] = "student"
    invite_code: str = ""


def user_out(user: User) -> dict:
    return {"username": user.username, "role": user.role, "name": user.full_name}


def _token_response(user: User) -> dict:
    return {"access_token": create_access_token(user.id, user.role), "token_type": "bearer",
            "user": user_out(user)}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = repo.get_user_by_username(db, body.username)
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "اسم المستخدم أو كلمة المرور غلط.")
    return _token_response(user)


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(body: SignupIn, db: Session = Depends(get_db)):
    if body.role in ("doctor", "ta"):
        code = settings.TEACHER_INVITE_CODE
        if not code or not hmac.compare_digest(body.invite_code.strip(), code):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "كود الدعوة غلط.")
    if repo.get_user_by_username(db, body.username):
        raise HTTPException(status.HTTP_409_CONFLICT, "اسم المستخدم ده مستخدم قبل كده، اختار غيره.")
    user = repo.create_user(db, body.username, body.name.strip(), hash_password(body.password), role=body.role)
    if settings.AUTO_ENROLL_ON_SIGNUP:  # demo only: join every course with the account role
        for course in repo.list_courses(db):
            repo.add_member(db, course.id, user.id, body.role)
    repo.log_action(db, user.id, "user.signup", "user", user.id, {"role": body.role})
    return _token_response(user)


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)
