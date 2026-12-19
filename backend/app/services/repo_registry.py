import json
import os
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv

# Always load backend/.env even if run from the project root
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def _get_registry_file() -> Path:
    """Return path to repos.json inside DATA_DIR."""
    data_dir = Path(os.getenv("DATA_DIR", "D:/codemind-data"))
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "repos.json"


def _load_all() -> dict:
    registry_file = _get_registry_file()
    if not registry_file.exists():
        return {}

    try:
        return json.loads(registry_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _save_all(data: dict) -> None:
    registry_file = _get_registry_file()
    registry_file.write_text(json.dumps(data, indent=2), encoding="utf-8")


def save_repo(repo_data: dict) -> dict:
    """Insert or update metadata for one indexed repository."""
    data = _load_all()
    repo_data = {
        **repo_data,
        "indexed_at": datetime.now(timezone.utc).isoformat(),
    }
    data[repo_data["repo_id"]] = repo_data
    _save_all(data)
    return repo_data


def list_repos() -> list[dict]:
    """Return all indexed repositories sorted newest first."""
    repos = list(_load_all().values())
    repos.sort(key=lambda item: item.get("indexed_at", ""), reverse=True)
    return repos


def get_repo(repo_id: str) -> dict | None:
    """Return metadata for one repository, or None if not found."""
    return _load_all().get(repo_id)


def delete_repo(repo_id: str) -> bool:
    """Remove a repository entry from repos.json."""
    data = _load_all()
    if repo_id not in data:
        return False
    del data[repo_id]
    _save_all(data)
    return True
