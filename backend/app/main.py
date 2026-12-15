from fastapi import FastAPI,Request
import logging
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.api.routes import auth, content, course, file, grading, review, submission
from app.core.config import settings
from app.core.swagger import configure_swagger
from app.db.repository import RepositoryError

app = FastAPI()

logger = logging.getLogger(__name__)
configure_swagger(app, title=settings.app_name)

for r in (auth, course, file, content, review, submission, grading):
  app.include_router(r.router, prefix="/api")

@app.exception_handler(StarletteHTTPException)
async def not_found_handler(request: Request, exc: StarletteHTTPException):
  if exc.status_code == 404:
    return JSONResponse(
        status_code=404,
        content={"detail": exc.detail or "Not found"},
    )
  return JSONResponse(
      status_code=exc.status_code,
      content={"detail": exc.detail},
  )

@app.exception_handler(RepositoryError)
async def data_rule_handler(request: Request, exc: RepositoryError):
  # a request that breaks a data rule (e.g. approve twice, bad SQL tables) -> 400 with the reason
  return JSONResponse(status_code=400, content={"detail": str(exc)})

@app.exception_handler(Exception)
async def global_error_handler(request: Request, exc: Exception):
  if type(exc).__name__.endswith("NotFoundError"):
    return JSONResponse(
        status_code=404,
        content={"detail": str(exc) or "Not found"},
    )
  logger.exception("Unhandled error on %s %s", request.method, request.url.path)
  return JSONResponse(
      status_code=500,
      content={"detail": "Internal server error"},
  )

@app.get("/", tags=["system"])
async def system():
    return {"name": settings.app_name, "status": "ok"}

@app.get("/health", tags=["system"])
async def health():
    return {"status": "ok"}