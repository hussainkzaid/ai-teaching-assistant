from fastapi import APIRouter, Depends, HTTPException, status
from app.core.deps import get_current_user, require_course_member, require_role
from app.core.roles import Role
from app.schemas.course import Course, CourseCreate, SqlDataset, SqlDatasetCreate, SqlSchema
from app.services import course_service
from app.services.course import CourseNotFoundError

router = APIRouter(prefix="/courses", tags=["courses"])

@router.get(
    "/",
    response_model=list[Course],
)
async def list_courses(user=Depends(get_current_user)):
  return await course_service.list_courses(user.id)

@router.get(
    "/{course_id}",
    response_model=Course,
)
async def get_course(course_id: int, user=Depends(get_current_user)):
  await require_course_member(course_id, user)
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
)
async def create_course(data: CourseCreate, user=Depends(require_role(Role.doctor, Role.ta))):
  return await course_service.create_course(data, creator_id=user.id)


@router.put(
    "/{course_id}",
    response_model=Course,
)
async def update_course(course_id: int, data: CourseCreate, user=Depends(require_role(Role.doctor, Role.ta))):
  await require_course_member(course_id, user, staff=True)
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
)
async def delete_course(course_id: int, user=Depends(require_role(Role.doctor, Role.ta))):
  await require_course_member(course_id, user, staff=True)
  try:
    await course_service.delete_course(course_id)
  except CourseNotFoundError as exc:
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=str(exc),
    )

# ---- SQL tables of the course (for SQL questions and SQL grading) ----
@router.get("/{course_id}/sql-schema", response_model=SqlSchema)
async def get_sql_schema(course_id: int, user=Depends(get_current_user)):
  await require_course_member(course_id, user)
  try:
    return await course_service.get_sql_schema(course_id)
  except CourseNotFoundError as exc:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

@router.get("/{course_id}/sql-datasets", response_model=list[SqlDataset])
async def list_sql_datasets(course_id: int, user=Depends(require_role(Role.doctor, Role.ta))):
  await require_course_member(course_id, user, staff=True)
  return await course_service.list_sql_datasets(course_id)

@router.post("/{course_id}/sql-datasets", response_model=SqlDataset, status_code=status.HTTP_201_CREATED)
async def add_sql_dataset(course_id: int, data: SqlDatasetCreate, user=Depends(require_role(Role.doctor, Role.ta))):
  await require_course_member(course_id, user, staff=True)
  return await course_service.add_sql_dataset(course_id, user.id, data)
