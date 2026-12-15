import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import settings

ACCESS = "access"
REFRESH = "refresh"  # used by services/auth.py


def hash_password(password: str) -> str:
  return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(password: str, hashed: str) -> bool:
  try:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
  except ValueError:
    return False

def create_access_token(user_id: int, role: str) -> str:
  expire = datetime.now(timezone.utc) + timedelta(
      minutes=settings.access_token_expire_minutes
  )
  payload = {
      "sub": str(user_id),
      "role": role,
      "type": ACCESS,
      "exp": expire,
  }
  return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)

def create_refresh_token(user_id: int) -> str:
  expire = datetime.now(timezone.utc) + timedelta(
      days=getattr(settings, "refresh_token_expire_days", 7)
  )
  payload = {
      "sub": str(user_id),
      "type": REFRESH,
      "jti": uuid.uuid4().hex,  # id of this token, so log out can revoke it
      "exp": expire,
  }
  return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)

def decode_token(token: str, expected_type: str | None = None) -> dict | None:
  try:
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.algorithm],
    )
    if expected_type and payload.get("type") != expected_type:
      return None
    return payload
  except jwt.PyJWTError:
    return None
