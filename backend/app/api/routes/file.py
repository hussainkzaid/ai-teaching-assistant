from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status
from app.core.deps import get_current_user, require_course_member, require_role
from app.core.roles import Role
from app.schemas.file import FileRecord
from app.services import file_storage

router = APIRouter(prefix="/files", tags=["files"])

@router.post(
    "/upload",
    response_model=FileRecord,
    status_code=status.HTTP_201_CREATED,
)
async def upload_file(
    background: BackgroundTasks,
    course_id: int = Form(...),
    file: UploadFile = File(...),
    user=Depends(require_role(Role.doctor, Role.ta)),
):
  await require_course_member(course_id, user, staff=True)
  try:
    record = await file_storage.save(course_id, file, user.id)
  except file_storage.CourseNotFoundError:
    raise HTTPException(status_code=404, detail="Course not found")
  except file_storage.FileValidationError as e:
    raise HTTPException(status_code=400, detail=str(e))
  background.add_task(file_storage.ingest, record.id, record.stored_path, course_id)
  return record

@router.get(
    "/course/{course_id}",
    response_model=list[FileRecord],
)
async def list_course_files(course_id: int, user=Depends(get_current_user)):
  await require_course_member(course_id, user)
  try:
    return await file_storage.list_files(course_id)
  except file_storage.CourseNotFoundError:
    raise HTTPException(status_code=404, detail="Course not found")

@router.delete(
    "/{file_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_file(file_id: int, user=Depends(require_role(Role.doctor, Role.ta))):
  try:
    f = await file_storage.get_file(file_id)
    await require_course_member(f.course_id, user, staff=True)
    await file_storage.delete_file(file_id, user.id)
  except file_storage.FileNotFoundError_:
    raise HTTPException(status_code=404, detail="File not found")
