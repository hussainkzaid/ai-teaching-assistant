from app.db import api_repository as repository


async def _get_pending(content_id: int):
  content = await repository.get_content(content_id)
  if content is None:
    return None
  if content.status != "pending_review":
    raise ValueError("Only drafts pending review can be reviewed")
  return content

async def list_pending(course_ids: list[int] | None = None):
  return await repository.list_content_by_status("pending_review", course_ids)

async def list_by_status(status: str | None, course_ids: list[int]):
  """Content of these courses, optionally with one status."""
  if status is None:
    out = []
    for s in ("pending_review", "published", "rejected"):
      out += await repository.list_content_by_status(s, course_ids)
    return out
  return await repository.list_content_by_status(status, course_ids)

async def edit_draft(content_id: int, body: dict, user_id: int | None = None):
  if await _get_pending(content_id) is None:
    return None
  return await repository.update_content_body(content_id, body, actor_id=user_id)

async def approve(content_id: int, comment: str | None, user_id: int | None = None):
  # approve = publish to the students (expected SQL results are saved here)
  if await _get_pending(content_id) is None:
    return None
  await repository.add_review_log(
      content_id, decision="approved", comment=comment, actor_id=user_id
  )
  return await repository.update_content_status(content_id, "published", actor_id=user_id)

async def reject(content_id: int, comment: str | None, user_id: int | None = None):
  if await _get_pending(content_id) is None:
    return None
  await repository.add_review_log(
      content_id, decision="rejected", comment=comment, actor_id=user_id
  )
  # the comment is shown to the author as the reason
  return await repository.update_content_status(content_id, "rejected", actor_id=user_id, reason=comment)

# ---- lecture slides: same review steps ----
async def _get_pending_slides(presentation_id: int):
  p = await repository.get_presentation(presentation_id)
  if p is None:
    return None
  if p.status != "pending_review":
    raise ValueError("Only drafts pending review can be reviewed")
  return p

async def list_presentations(status: str | None, course_ids: list[int]):
  return await repository.list_presentations(course_ids, status)

async def edit_presentation(presentation_id: int, body: dict, user_id: int):
  if await _get_pending_slides(presentation_id) is None:
    return None
  return await repository.update_presentation_body(presentation_id, body, user_id)

async def approve_presentation(presentation_id: int, comment: str | None, user_id: int):
  if await _get_pending_slides(presentation_id) is None:
    return None
  await repository.add_review_log(presentation_id, "approved", comment, user_id, kind="presentation")
  return await repository.update_presentation_status(presentation_id, "published", user_id)

async def reject_presentation(presentation_id: int, comment: str | None, user_id: int):
  if await _get_pending_slides(presentation_id) is None:
    return None
  await repository.add_review_log(presentation_id, "rejected", comment, user_id, kind="presentation")
  return await repository.update_presentation_status(presentation_id, "rejected", user_id, reason=comment)

async def stats(user_id: int, role: str):
  return await repository.stats(user_id, role)
