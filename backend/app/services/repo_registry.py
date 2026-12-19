# json reads and writes repos.json on disk
import json
# os reads DATA_DIR from environment variables
import os
# datetime adds a UTC timestamp whenever a repository is indexed
from datetime import datetime, timezone
# Path handles filesystem paths safely on Windows
from pathlib import Path
# load_dotenv loads values from backend/.env
from dotenv import load_dotenv

# Always load backend/.env even if run from the project root folder
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def _get_registry_file() -> Path:
    """Return the path to D:/codemind-data/repos.json (creating folder if missing)."""
    # Read DATA_DIR from .env (default outside OneDrive to avoid SQLite sync locks)
    data_dir = Path(os.getenv("DATA_DIR", "D:/codemind-data"))
    # Create the folder if it does not already exist
    data_dir.mkdir(parents=True, exist_ok=True)
    # Return full path to the registry JSON file
    return data_dir / "repos.json"


def _load_all() -> dict:
    """Read all saved repositories from repos.json as a dict keyed by repo_id."""
    registry_file = _get_registry_file()
    # Return empty dict on first run before any repo is indexed
    if not registry_file.exists():
        return {}

    try:
        # Parse JSON text into a Python dictionary
        return json.loads(registry_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        # Recover safely if repos.json ever gets corrupted or empty
        return {}


def _save_all(data: dict) -> None:
    """Write the complete repository dictionary back to repos.json."""
    registry_file = _get_registry_file()
    # Format JSON nicely with 2-space indentation so humans can read it
    registry_file.write_text(json.dumps(data, indent=2), encoding="utf-8")


def save_repo(repo_data: dict) -> dict:
    """Insert or update metadata for one indexed repository."""
    # Load existing repos
    data = _load_all()
    # Attach the current UTC timestamp as indexed_at
    repo_data = {
        **repo_data,
        "indexed_at": datetime.now(timezone.utc).isoformat(),
    }
    # Store under its unique repo_id (e.g., "octocat__hello-world")
    data[repo_data["repo_id"]] = repo_data
    # Save updated dictionary to disk
    _save_all(data)
    # Return the saved record
    return repo_data


def list_repos() -> list[dict]:
    """Return all indexed repositories sorted newest first."""
    # Extract dict values as a simple list
    repos = list(_load_all().values())
    # Sort descending by indexed_at ISO timestamp
    repos.sort(key=lambda item: item.get("indexed_at", ""), reverse=True)
    return repos


def get_repo(repo_id: str) -> dict | None:
    """Return metadata for one repository, or None if not found."""
    return _load_all().get(repo_id)


def delete_repo(repo_id: str) -> bool:
    """Remove one repository entry from repos.json."""
    data = _load_all()
    # Return False if it wasn't present
    if repo_id not in data:
        return False
    # Delete the key and save the updated file
    del data[repo_id]
    _save_all(data)
    return True
