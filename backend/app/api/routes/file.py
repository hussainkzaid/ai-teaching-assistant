from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from app.core.deps import get_current_user, require_role
from app.core.roles import Role
from app.schemas.file import FileRecord
from app.services import file_storage

router = APIRouter(prefix="/files", tags=["files"])

@router.post(
    "/upload",
    response_model=FileRecord,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(Role.doctor, Role.ta))],
)
async def upload_file(course_id: int = Form(...), file: UploadFile = File(...)):
  try:
    return await file_storage.save_and_ingest(course_id, file)
  except file_storage.CourseNotFoundError:
    raise HTTPException(status_code=404, detail="Course not found")
  except file_storage.FileValidationError as e:
    raise HTTPException(status_code=400, detail=str(e))

@router.get(
    "/course/{course_id}",
    response_model=list[FileRecord],
    dependencies=[Depends(get_current_user)],
)
async def list_course_files(course_id: int):
  try:
    return await file_storage.list_files(course_id)
  except file_storage.CourseNotFoundError:
    raise HTTPException(status_code=404, detail="Course not found")
