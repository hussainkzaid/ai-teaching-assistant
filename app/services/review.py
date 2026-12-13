from app.db import repository


def _get_pending(content_id: int):
    content = repository.get_content(content_id)
    if content is None:
        return None
    if content.status != "pending_review":
        raise ValueError("Only drafts pending review can be reviewed")
    return content


def list_pending():
    return repository.list_content_by_status("pending_review")


def edit_draft(content_id: int, body: dict):
    if _get_pending(content_id) is None:
        return None
    return repository.update_content_body(content_id, body)


def approve(content_id: int, comment: str | None):
    if _get_pending(content_id) is None:
        return None
    repository.add_review_log(content_id, decision="approved", comment=comment)
    return repository.update_content_status(content_id, "published")


def reject(content_id: int, comment: str | None):
    if _get_pending(content_id) is None:
        return None
    repository.add_review_log(content_id, decision="rejected", comment=comment)
    return repository.update_content_status(content_id, "rejected")