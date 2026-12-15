import hmac
from datetime import datetime, timezone
from app.core import security
from app.core.config import settings
from app.core.roles import Role
from app.db import api_repository as repository
from app.schemas.auth import LoginRequest, RegisterRequest

SELF_REGISTER_ROLES = {Role.student}

class EmailAlreadyExistsError(Exception):
  "Raised when the email is already registered."
class InvalidCredentialsError(Exception):
  "Raised when authentication credentials or token are invalid."
class RoleNotAllowedError(Exception):
  "Raised when self-registration is requested for a disallowed role."

def _issue_tokens(user) -> dict:
  return {
      "access_token": security.create_access_token(user.id, Role(user.role)),
      "refresh_token": security.create_refresh_token(user.id),
  }

def _invite_ok(code: str) -> bool:
  expected = settings.TEACHER_INVITE_CODE
  return bool(expected) and hmac.compare_digest(code.strip(), expected)

async def register(data: RegisterRequest):
  # students sign up freely; doctors and TAs need the invite code
  if data.role not in SELF_REGISTER_ROLES and not _invite_ok(data.invite_code):
    raise RoleNotAllowedError()
  if await repository.get_user_by_email(data.email) is not None:
    raise EmailAlreadyExistsError()
  return await repository.create_user(
      name=data.name,
      email=data.email,
      phone=data.phone,
      role=data.role.value,
      hashed_password=security.hash_password(data.password),
  )

async def login(data: LoginRequest) -> dict:
  user = await repository.get_user_by_email(data.email)
  if user is None or not security.verify_password(
      data.password, user.hashed_password
  ):
    raise InvalidCredentialsError()
  return _issue_tokens(user)

async def refresh(refresh_token: str) -> dict:
  payload = security.decode_token(refresh_token, security.REFRESH)
  jti = payload.get("jti") if payload else None
  sub = payload.get("sub") if payload else None
  if not payload or not jti or not sub:
    raise InvalidCredentialsError()
  if await repository.is_token_revoked(jti):
    raise InvalidCredentialsError()
  user = await repository.get_user_by_id(int(sub))
  if user is None:
    raise InvalidCredentialsError()
  return _issue_tokens(user)

async def logout(refresh_token: str) -> None:
  payload = security.decode_token(refresh_token, security.REFRESH)
  if not payload:
    return
  jti = payload.get("jti")
  exp = payload.get("exp")
  if not jti or exp is None:
    return
  await repository.revoke_token(
      jti,
      datetime.fromtimestamp(exp, tz=timezone.utc),
  )

async def get_user(user_id: int):
  return await repository.get_user_by_id(user_id)
