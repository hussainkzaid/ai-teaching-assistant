from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings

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


# TODO: Include routers later
# from app.api.routes import auth, courses, exams, chat
# app.include_router(auth.router, prefix="/api/v1/auth", tags=["Auth"])
# app.include_router(courses.router, prefix="/api/v1/courses", tags=["Courses"])
# app.include_router(exams.router, prefix="/api/v1/exams", tags=["Exams"])
# app.include_router(chat.router, prefix="/api/v1/chat", tags=["Chat"])
