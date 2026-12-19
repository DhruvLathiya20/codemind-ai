# json saves and loads each repository's chat messages
import json
# os reads DATA_DIR from environment variables
import os
# re sanitizes repo_id into a safe filename
import re
# Path safely constructs cross-platform file paths
from pathlib import Path
# load_dotenv loads settings from backend/.env
from dotenv import load_dotenv

# Always load backend/.env even if run from the project root folder
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def get_chats_dir() -> Path:
    """Return the folder storing one JSON chat file per repository."""
    # Read DATA_DIR from .env (default outside OneDrive)
    data_dir = Path(os.getenv("DATA_DIR", "D:/codemind-data"))
    # Chat history files live in D:/codemind-data/chats/
    chats_dir = data_dir / "chats"
    # Create the folder if it does not exist yet
    chats_dir.mkdir(parents=True, exist_ok=True)
    return chats_dir


def _get_chat_file(repo_id: str) -> Path:
    """Return a safe, isolated JSON file path for one repository's chat."""
    # Resolve the base chats directory
    chats_dir = get_chats_dir().resolve()
    # Replace any unsafe characters so repo_id cannot escape the folder
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", repo_id.lower()).strip("_-")
    if not safe_name:
        raise ValueError("Invalid repository id.")

    # Combine base folder + safe filename
    chat_file = (chats_dir / f"{safe_name}.json").resolve()
    # Extra security check: ensure the file stays directly inside chats_dir
    if chat_file.parent != chats_dir:
        raise ValueError("Unsafe chat history path detected.")
    return chat_file


def load_history(repo_id: str) -> list[dict]:
    """Load saved chat messages for one repository."""
    chat_file = _get_chat_file(repo_id)
    # Return empty list if this repo has no chat history yet
    if not chat_file.exists():
        return []

    # Read raw text from disk
    raw = chat_file.read_text(encoding="utf-8")
    try:
        # Convert JSON string into a Python list of message dicts
        return json.loads(raw)
    except json.JSONDecodeError:
        # Recover safely if JSON is corrupted
        return []


def save_message(
    repo_id: str,
    role: str,
    content: str,
    sources: list[dict] | None = None,
) -> list[dict]:
    """Append one message (user or assistant) to this repo's JSON history."""
    # Load existing messages first
    history = load_history(repo_id)
    # Build the new message dictionary
    message = {
        # "user" or "assistant"
        "role": role,
        # Question or AI answer text
        "content": content,
        # List of source dicts cited by the AI (empty list for user messages)
        "sources": sources or [],
    }
    # Add the new message to the end of history
    history.append(message)

    # Save the updated list back to disk with readable formatting
    chat_file = _get_chat_file(repo_id)
    chat_file.write_text(json.dumps(history, indent=2), encoding="utf-8")
    return history


def format_history(history: list[dict], max_messages: int = 6) -> str:
    """Turn the most recent messages into plain text for LangChain prompts."""
    # Keep only the last `max_messages` messages so prompts stay small and fast
    recent = history[-max_messages:]
    if not recent:
        return "No previous conversation."

    # Format each turn as "User: ..." or "Assistant: ..."
    lines = []
    for msg in recent:
        label = "User" if msg["role"] == "user" else "Assistant"
        lines.append(f"{label}: {msg['content']}")
    # Join all turns with newlines
    return "\n".join(lines)


def clear_history(repo_id: str) -> None:
    """Delete saved chat history for one repository."""
    chat_file = _get_chat_file(repo_id)
    # Remove the file only if it exists
    if chat_file.exists():
        chat_file.unlink()
