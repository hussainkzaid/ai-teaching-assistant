from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core import security
from app.core.roles import Role
from app.db import repository

bearer_scheme = HTTPBearer(auto_error=False)

def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )

def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    if credentials is None:
        raise _unauthorized()
    payload = security.decode_token(credentials.credentials)
    if payload is None:
        raise _unauthorized()
    user = repository.get_user_by_id(int(payload["sub"]))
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