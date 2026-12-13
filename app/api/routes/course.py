from fastapi import APIRouter, HTTPException, status

from app.schemas.course import Course, CourseCreate
from app.services import course_service
from app.services.course import CourseNotFoundError

router = APIRouter(prefix="/courses", tags=["courses"])

@router.get("/", response_model=list[Course])
async def list_courses():
    return course_service.list_courses()

@router.get("/{course_id}", response_model=Course)
async def get_course(course_id: int):
    try:
        return course_service.get_course(course_id)
    except CourseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )

@router.post("/", response_model=Course, status_code=status.HTTP_201_CREATED)
async def create_course(data: CourseCreate):
    return course_service.create_course(data)

@router.put("/{course_id}", response_model=Course)
async def update_course(course_id: int, data: CourseCreate):
    try:
        return course_service.update_course(course_id, data)
    except CourseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )

@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(course_id: int):
    try:
        course_service.delete_course(course_id)
    except CourseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )