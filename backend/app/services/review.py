from app.db import repository


async def _get_pending(content_id: int):
  content = await repository.get_content(content_id)
  if content is None:
    return None
  if content.status != "pending_review":
    raise ValueError("Only drafts pending review can be reviewed")
  return content

async def list_pending():
  return await repository.list_content_by_status("pending_review")

async def edit_draft(content_id: int, body: dict):
  if await _get_pending(content_id) is None:
    return None
  return await repository.update_content_body(content_id, body)

async def approve(content_id: int, comment: str | None):
  if await _get_pending(content_id) is None:
    return None
  await repository.add_review_log(
      content_id, decision="approved", comment=comment
  )
  return await repository.update_content_status(content_id, "published")

async def reject(content_id: int, comment: str | None):
  if await _get_pending(content_id) is None:
    return None
  await repository.add_review_log(
      content_id, decision="rejected", comment=comment
  )
  return await repository.update_content_status(content_id, "rejected")
