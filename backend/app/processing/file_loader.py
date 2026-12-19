import os
from collections import Counter
from pathlib import Path
from dotenv import load_dotenv

# Always load backend/.env even if run from the project root
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Supported file extensions mapped to programming languages
EXTENSION_TO_LANGUAGE = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".go": "go",
    ".php": "php",
    ".rb": "ruby",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".sql": "sql",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".md": "markdown",
}

# Folders to skip completely
EXCLUDED_DIRS = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "env",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "target",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
}

# Secret or generated files to always skip (lowercase names)
EXCLUDED_FILES = {
    ".env",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "composer.lock",
    "poetry.lock",
    "cargo.lock",
    "gemfile.lock",
    "credentials.json",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "id_rsa",
    "id_ed25519",
}

# Secret or generated file endings to skip (lowercase)
EXCLUDED_ENDINGS = (
    ".min.js",
    ".min.css",
    ".bundle.js",
    ".map",
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".pyc",
)


def is_excluded_file(file_name: str) -> bool:
    """Return True if a file is a secret or generated file we should skip."""
    lower = file_name.lower()

    if lower in EXCLUDED_FILES:
        return True

    # Skip .env.local, .env.production, .env.development, etc.
    if lower.startswith(".env."):
        return True

    if lower.endswith(EXCLUDED_ENDINGS):
        return True

    return False


def is_binary_bytes(sample: bytes) -> bool:
    """Simple check: binary files usually contain null bytes."""
    return b"\x00" in sample


def clean_text(text: str) -> str:
    """Normalize line endings and remove extra trailing spaces."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def load_repository_files(repo_path: str | Path, repo_name: str) -> list[dict]:
    """Read all safe, supported source code files from a cloned repository."""
    root_path = Path(repo_path).resolve()
    if not root_path.exists() or not root_path.is_dir():
        raise ValueError(f"Repository folder not found: {root_path}")

    max_file_kb = float(os.getenv("MAX_FILE_SIZE_KB", "500"))
    max_file_bytes = int(max_file_kb * 1024)
    documents = []

    for current_root, dirnames, filenames in os.walk(root_path, followlinks=False):
        # Stop os.walk from entering excluded folders
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]

        for file_name in filenames:
            if is_excluded_file(file_name):
                continue

            file_path = Path(current_root) / file_name

            # Skip symbolic links for safety
            if file_path.is_symlink():
                continue

            resolved = file_path.resolve()
            if not resolved.is_relative_to(root_path):
                continue

            ext = resolved.suffix.lower()
            language = EXTENSION_TO_LANGUAGE.get(ext)
            if not language and ext == "" and file_name.lower() == "readme":
                language = "markdown"
            if not language:
                continue

            file_size = resolved.stat().st_size
            if file_size == 0 or file_size > max_file_bytes:
                continue

            # Read raw bytes first to detect binary content safely
            raw = resolved.read_bytes()
            if is_binary_bytes(raw[:4096]):
                continue

            text = clean_text(raw.decode("utf-8", errors="ignore"))
            if not text:
                continue

            rel_path = resolved.relative_to(root_path).as_posix()
            documents.append(
                {
                    "repo_name": repo_name,
                    "file_name": file_name,
                    "file_path": rel_path,
                    "extension": ext,
                    "language": language,
                    "size_kb": round(file_size / 1024, 2),
                    "content": text,
                }
            )

    return documents


def get_language_stats(documents: list[dict]) -> dict[str, int]:
    """Count how many loaded files belong to each programming language."""
    counts = Counter(doc["language"] for doc in documents)
    return dict(counts.most_common())
