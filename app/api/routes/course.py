from fastapi import APIRouter, Depends, HTTPException, status
from app.core.deps import get_current_user, require_role
from app.core.roles import Role
from app.schemas.course import Course, CourseCreate
from app.services import course_service
from app.services.course import CourseNotFoundError

router = APIRouter(prefix="/courses", tags=["courses"])

@router.get(
    "/",
    response_model=list[Course],
    dependencies=[Depends(get_current_user)],
)
async def list_courses():
  return await course_service.list_courses()

@router.get(
    "/{course_id}",
    response_model=Course,
    dependencies=[Depends(get_current_user)],
)
async def get_course(course_id: int):
  try:
    return await course_service.get_course(course_id)
  except CourseNotFoundError as exc:
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=str(exc),
    )

@router.post(
    "/",
    response_model=Course,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def create_course(data: CourseCreate):
  return await course_service.create_course(data)


@router.put(
    "/{course_id}",
    response_model=Course,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def update_course(course_id: int, data: CourseCreate):
  try:
    return await course_service.update_course(course_id, data)
  except CourseNotFoundError as exc:
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=str(exc),
    )

@router.delete(
    "/{course_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def delete_course(course_id: int):
  try:
    await course_service.delete_course(course_id)
  except CourseNotFoundError as exc:
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=str(exc),
    )
