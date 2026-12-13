from fastapi import FastAPI
from app.api.routes import courses, files, content, reviews, submissions, grading
from app.core.config import settings

app = FastAPI(title=settings.app_name)

for r in (courses, files, content, reviews, submissions, grading):
    app.include_router(r.router)

@app.get("/", tags=["system"])
async def system():
    return { "name": settings.app_name,"status": "ok"}

@app.get("/health", tags=["system"])
async def health():
    return {"status": "ok"}