from fastapi import APIRouter, Depends, HTTPException, status
from app.core.deps import get_current_user
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserOut,
)
from app.services import auth_service
router = APIRouter(prefix="/auth", tags=["auth"])

def _unauthorized(detail: str = "Invalid credentials") -> HTTPException:
  return HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED,
      detail=detail,
      headers={"WWW-Authenticate": "Bearer"},
  )

@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest):
  try:
    return await auth_service.register(data)
  except auth_service.RoleNotAllowedError:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="This role needs a valid invite code",
    )
  except auth_service.EmailAlreadyExistsError:
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Email already registered",
    )

@router.post("/login", response_model=TokenPair)
async def login(data: LoginRequest):
  try:
    return await auth_service.login(data)
  except auth_service.InvalidCredentialsError:
    raise _unauthorized()

@router.get("/refresh", response_model=TokenPair)
async def refresh(data: RefreshRequest):
  try:
    return await auth_service.refresh(data.refresh_token)
  except auth_service.InvalidCredentialsError:
    raise _unauthorized("Invalid or expired refresh token")

@router.delete(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(get_current_user)],
)
async def logout(data: RefreshRequest):
  await auth_service.logout(data.refresh_token)

@router.get("/me", response_model=UserOut)
async def me(user=Depends(get_current_user)):
  return user
