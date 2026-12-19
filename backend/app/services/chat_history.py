import json
import os
import re
from pathlib import Path
from dotenv import load_dotenv

# Always load backend/.env even if run from the project root
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def get_chats_dir() -> Path:
    """Return the folder where per-repository chat histories are stored."""
    data_dir = Path(os.getenv("DATA_DIR", "D:/codemind-data"))
    chats_dir = data_dir / "chats"
    chats_dir.mkdir(parents=True, exist_ok=True)
    return chats_dir


def _get_chat_file(repo_id: str) -> Path:
    """Return a safe JSON file path isolated for one repository."""
    chats_dir = get_chats_dir().resolve()
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", repo_id.lower()).strip("_-")
    if not safe_name:
        raise ValueError("Invalid repository id.")

    chat_file = (chats_dir / f"{safe_name}.json").resolve()
    if chat_file.parent != chats_dir:
        raise ValueError("Unsafe chat history path detected.")
    return chat_file


def load_history(repo_id: str) -> list[dict]:
    """Load saved chat messages for one repository."""
    chat_file = _get_chat_file(repo_id)
    if not chat_file.exists():
        return []

    raw = chat_file.read_text(encoding="utf-8")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return []


def save_message(
    repo_id: str,
    role: str,
    content: str,
    sources: list[dict] | None = None,
) -> list[dict]:
    """Append one message (user or assistant) to this repository's history."""
    history = load_history(repo_id)
    message = {
        "role": role,
        "content": content,
        "sources": sources or [],
    }
    history.append(message)

    chat_file = _get_chat_file(repo_id)
    chat_file.write_text(json.dumps(history, indent=2), encoding="utf-8")
    return history


def format_history(history: list[dict], max_messages: int = 6) -> str:
    """Format the most recent chat messages into simple text for prompts."""
    recent = history[-max_messages:]
    if not recent:
        return "No previous conversation."

    lines = []
    for msg in recent:
        label = "User" if msg["role"] == "user" else "Assistant"
        lines.append(f"{label}: {msg['content']}")
    return "\n".join(lines)


def clear_history(repo_id: str) -> None:
    """Delete saved chat history for one repository."""
    chat_file = _get_chat_file(repo_id)
    if chat_file.exists():
        chat_file.unlink()
