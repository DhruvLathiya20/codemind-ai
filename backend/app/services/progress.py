"""Simple in-memory progress tracker for repository indexing."""

# Global dictionary storing the latest indexing status (polled by GET /api/repos/progress)
_progress = {
    # True while a repository is actively being cloned/embedded
    "active": False,
    # GitHub URL currently being indexed
    "repo_url": "",
    # Short stage name: idle / cloning / loading / chunking / embedding / done / error
    "stage": "idle",
    # Human-readable message displayed in the UI progress bar
    "message": "",
    # Number of chunks saved so far
    "current": 0,
    # Total number of chunks to save
    "total": 0,
    # Completion percentage from 0 to 100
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
    """Update the live indexing progress dictionary."""
    # Only overwrite repo_url when a new URL is explicitly passed
    if repo_url is not None:
        _progress["repo_url"] = repo_url

    # Automatically compute percentage from current/total if caller didn't pass one
    if percent is None:
        if total > 0:
            percent = int(round((current / total) * 100))
        else:
            percent = 0

    # Save all updated status fields
    _progress["active"] = active
    _progress["stage"] = stage
    _progress["message"] = message
    _progress["current"] = current
    _progress["total"] = total
    # Clamp percent strictly between 0 and 100
    _progress["percent"] = max(0, min(100, percent))


def get_progress() -> dict:
    """Return a safe copy of the latest indexing progress."""
    return dict(_progress)


def reset_progress(message: str = "Done") -> None:
    """Mark indexing as complete (100% and inactive)."""
    _progress["active"] = False
    _progress["stage"] = "done"
    _progress["message"] = message
    _progress["percent"] = 100
