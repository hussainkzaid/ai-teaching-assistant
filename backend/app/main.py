from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import auth, content, courses, files, grading, reviews, submissions
from app.core.config import settings
from app.db.repository import RepositoryError
from app.services.file_storage import StorageError

app = FastAPI(
    title=settings.APP_NAME,
    description="AI Teaching Assistant API for professors and TAs",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS - allow Streamlit frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # في الإنتاج حدد الدومين
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "message": "AI Teaching Assistant API is running",
        "version": "0.1.0",
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


# ---------------------------------------------------------------------------
# Errors: data-rule errors from the repository become 400, storage errors 400.
# ---------------------------------------------------------------------------
@app.exception_handler(RepositoryError)
async def repository_error(_: Request, err: RepositoryError):
    return JSONResponse(status_code=400, content={"detail": str(err)})


@app.exception_handler(StorageError)
async def storage_error(_: Request, err: StorageError):
    return JSONResponse(status_code=400, content={"detail": str(err)})


# The frontend (frontend/api_client.py) calls these paths without a prefix.
for module in (auth, courses, files, content, reviews, submissions, grading):
    app.include_router(module.router)
