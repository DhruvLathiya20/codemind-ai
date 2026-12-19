# os walks through repository folders
import os
# Counter counts how many files belong to each programming language
from collections import Counter
# Path handles file paths and extensions cleanly
from pathlib import Path
# load_dotenv loads MAX_FILE_SIZE_KB from backend/.env
from dotenv import load_dotenv

# Always load backend/.env even if run from the project root
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Supported source code extensions mapped to normalized language names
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

# Dependency, build, and cache folders to skip completely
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

# Secret files and noisy lock files that should NEVER be indexed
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

# Minified, compiled, certificate, and private-key file endings to skip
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
    """Return True if a file is a secret, lock file, or generated bundle."""
    # Convert to lowercase so checks are case-insensitive
    lower = file_name.lower()

    # Exact filename match (e.g., ".env", "package-lock.json")
    if lower in EXCLUDED_FILES:
        return True

    # Block environment variants like ".env.local" or ".env.production"
    if lower.startswith(".env."):
        return True

    # Block disallowed endings like ".pem", ".min.js", ".pyc"
    if lower.endswith(EXCLUDED_ENDINGS):
        return True

    return False


def is_binary_bytes(sample: bytes) -> bool:
    """Return True if raw file bytes look binary (contain null bytes)."""
    return b"\x00" in sample


def clean_text(text: str) -> str:
    """Normalize Windows/Mac line endings to Unix `\n` and trim whitespace."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def load_repository_files(repo_path: str | Path, repo_name: str) -> list[dict]:
    """Read all safe, supported source code files from a cloned repository."""
    # Resolve the repository root folder to an absolute path
    root_path = Path(repo_path).resolve()
    if not root_path.exists() or not root_path.is_dir():
        raise ValueError(f"Repository folder not found: {root_path}")

    # Read maximum allowed size per file from .env (default 500 KB)
    max_file_kb = float(os.getenv("MAX_FILE_SIZE_KB", "500"))
    max_file_bytes = int(max_file_kb * 1024)
    # List that will hold one dictionary per loaded source file
    documents = []

    # Walk through every folder (without following symlinks)
    for current_root, dirnames, filenames in os.walk(root_path, followlinks=False):
        # Modifying dirnames[:] in-place stops os.walk from entering excluded folders
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]

        for file_name in filenames:
            # Skip secret, lock, and generated files
            if is_excluded_file(file_name):
                continue

            file_path = Path(current_root) / file_name

            # Skip symbolic links for security
            if file_path.is_symlink():
                continue

            # Ensure resolved path stays inside the cloned repository root
            resolved = file_path.resolve()
            if not resolved.is_relative_to(root_path):
                continue

            # Check extension to detect supported programming language
            ext = resolved.suffix.lower()
            language = EXTENSION_TO_LANGUAGE.get(ext)
            # Also support extensionless "README" files as markdown
            if not language and ext == "" and file_name.lower() == "readme":
                language = "markdown"
            if not language:
                continue

            # Skip empty files and files larger than MAX_FILE_SIZE_KB
            file_size = resolved.stat().st_size
            if file_size == 0 or file_size > max_file_bytes:
                continue

            # Read raw bytes first to catch binary files disguised with code extensions
            raw = resolved.read_bytes()
            if is_binary_bytes(raw[:4096]):
                continue

            # Decode bytes safely into UTF-8 text and normalize newlines
            text = clean_text(raw.decode("utf-8", errors="ignore"))
            if not text:
                continue

            # Convert absolute path into clean relative POSIX path (e.g., "src/app.py")
            rel_path = resolved.relative_to(root_path).as_posix()
            # Append structured file dictionary for the chunker (code_chunker.py)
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
    # Count occurrences of each language name
    counts = Counter(doc["language"] for doc in documents)
    # Return sorted dict from most-common language to least-common
    return dict(counts.most_common())
