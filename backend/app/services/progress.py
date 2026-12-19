"""Simple in-memory progress tracker for repository indexing."""

_progress = {
    "active": False,
    "repo_url": "",
    "stage": "idle",
    "message": "",
    "current": 0,
    "total": 0,
    "percent": 0,
}


def set_progress(
    stage: str,
    message: str,
    current: int = 0,
    total: int = 0,
    percent: int | None = None,
    repo_url: str | None = None,
    active: bool = True,
) -> None:
    """Update the current repository indexing progress."""
    if repo_url is not None:
        _progress["repo_url"] = repo_url

    if percent is None:
        if total > 0:
            percent = int(round((current / total) * 100))
        else:
            percent = 0

    _progress["active"] = active
    _progress["stage"] = stage
    _progress["message"] = message
    _progress["current"] = current
    _progress["total"] = total
    _progress["percent"] = max(0, min(100, percent))


def get_progress() -> dict:
    """Return a copy of the latest indexing progress."""
    return dict(_progress)


def reset_progress(message: str = "Done") -> None:
    """Mark indexing as finished."""
    _progress["active"] = False
    _progress["stage"] = "done"
    _progress["message"] = message
    _progress["percent"] = 100
