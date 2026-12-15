"""Content routes

Owner: Role 3 - Backend / API
Does: Ask the AI (Role 6, through agents.workflow) for a draft and save it for review.
Nothing reaches students until a doctor or TA approves it on the review page.

    POST /content/generate      ContentRequest       -> record (kind "content", status "pending_review")
    POST /content/presentation  PresentationRequest  -> record (kind "presentation")
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agents.workflow import WorkflowError, run_task
from app.core.deps import check_course_access, get_db, require_staff
from app.db import repository as repo
from app.db.models import User
from app.services.records import (
    Names, assessment_record, course_dataset, draft_meta, presentation_record, question_rows, slide_rows,
)

router = APIRouter(prefix="/content", tags=["Content"])

CONTENT_META = ("warnings", "requested_questions", "generated_at", "request")
SLIDES_META = ("warnings", "requested_slides", "generated_at", "request")


def _validate(model_name: str, payload: dict[str, Any]) -> None:
    """Check the request against Role 6's schema before spending an LLM call."""
    try:
        from app.agents import schemas
    except ImportError:
        return
    model = getattr(schemas, model_name, None)
    if model is None:
        return
    try:
        model(**payload)
    except ValidationError as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, err.errors(include_url=False)) from err


def _run(task: str, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        return run_task(task, payload)
    except WorkflowError as err:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"التوليد فشل، جرّب تاني. ({err})") from err


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_content(payload: dict[str, Any] = Body(...), user: User = Depends(require_staff),
                     db: Session = Depends(get_db)):
    cid = check_course_access(db, user, payload.get("course_id"), staff=True)
    payload = {**payload, "course_id": str(cid)}
    dataset = course_dataset(db, cid)
    if "sql" in (payload.get("question_types") or []):
        if dataset is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                "المادة مفيهاش جداول SQL. أضفها الأول من /courses/{id}/sql-datasets.")
        if not payload.get("sql_schema_ddl"):
            payload["sql_schema_ddl"] = repo.get_sql_schema_ddl(dataset)
    _validate("ContentRequest", payload)

    draft = _run("create_content", payload)
    a = repo.save_draft(
        db, cid, user.id,
        kind=draft["content_type"],
        title=draft["title"],
        questions=question_rows(draft["questions"], dataset.id if dataset else None),
        difficulty=draft.get("difficulty") or "mixed",
        topic=draft.get("topic"),
        meta=draft_meta(draft, CONTENT_META),
    )
    db.flush()
    return assessment_record(db, repo.get_assessment(db, a.id), Names(db))


@router.post("/presentation", status_code=status.HTTP_201_CREATED)
def generate_presentation(payload: dict[str, Any] = Body(...), user: User = Depends(require_staff),
                          db: Session = Depends(get_db)):
    cid = check_course_access(db, user, payload.get("course_id"), staff=True)
    payload = {**payload, "course_id": str(cid)}
    _validate("PresentationRequest", payload)

    draft = _run("create_presentation", payload)
    p = repo.save_presentation_draft(
        db, cid, user.id,
        title=draft["title"],
        topic=draft.get("topic") or payload.get("topic", ""),
        slides=slide_rows(draft["slides"]),
        meta=draft_meta(draft, SLIDES_META),
    )
    db.flush()
    return presentation_record(repo.get_presentation(db, p.id), Names(db))
