"""Build real repository structure and key architectural file context."""

# Counter counts how many files live inside each top-level folder
from collections import Counter
# Path extracts filenames and resolves safe absolute paths
from pathlib import Path
# Document wraps file text + metadata for LangChain chains
from langchain_core.documents import Document

# Security helpers from file_loader.py to block secrets and binary files
from app.processing.file_loader import is_binary_bytes, is_excluded_file

# Keywords that signal a broad architecture, overview, or structure question
OVERVIEW_KEYWORDS = (
    "architecture",
    "architacture",
    "folder structure",
    "directory structure",
    "project structure",
    "file structure",
    "overview",
    "tech stack",
    "technology stack",
    "technologies",
    "what does this repo",
    "what is this repo",
    "about this project",
    "about this repo",
    "explain this project",
    "explain the project",
    "explain project",
    "how is this project organized",
    "how does this project work",
    "summary",
    "summarize",
    "entry point",
    "entrypoint",
    "main files",
    "startup",
)

# High-value files that explain a project's architecture, stack, and entry points
KEY_FILENAMES = {
    "readme.md",
    "readme",
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "go.mod",
    "docker-compose.yml",
    "docker-compose.yaml",
    "dockerfile",
    "cargo.toml",
    "composer.json",
    "main.py",
    "app.py",
    "server.py",
    "main.go",
    "index.ts",
    "index.js",
    "server.ts",
    "app.tsx",
    "main.tsx",
}


def is_overview_question(question: str) -> bool:
    """Return True if the user is asking a broad architecture/overview question."""
    # Lowercase so matching is case-insensitive
    lower = question.lower()
    # Check if any overview keyword appears anywhere inside the question
    return any(keyword in lower for keyword in OVERVIEW_KEYWORDS)


def build_repo_tree_summary(repo: dict, max_paths: int = 120) -> str:
    """Build a compact text summary of repo stats, folders, and sample file paths."""
    # Read indexed file metadata list stored in repos.json
    files = repo.get("files", [])
    # Read language count dictionary (e.g., {"python": 38, "typescript": 148})
    languages = repo.get("languages", {})
    # Format language breakdown sorted from most files to fewest
    lang_text = ", ".join(
        f"{lang}: {count}"
        for lang, count in sorted(languages.items(), key=lambda x: -x[1])
    )

    # Count how many files live inside each top-level folder
    folder_counts = Counter()
    for f in files:
        path = f.get("file_path", "")
        if "/" in path:
            # Take the first folder segment (e.g., "services/ai/app.py" -> "services/")
            top = path.split("/", 1)[0]
            folder_counts[f"{top}/"] += 1
        else:
            # Files directly inside the repository root
            folder_counts["(root)"] += 1

    # Format top 20 folders into readable bullet lines
    folder_lines = [
        f"- {folder}: {count} files"
        for folder, count in folder_counts.most_common(20)
    ]

    # Collect important files first so the LLM always sees README/manifests/entry points
    prioritized = []
    seen = set()

    for f in files:
        path = f.get("file_path", "")
        name = Path(path).name.lower()
        # Count folder depth (root = 0, one folder deep = 1, etc.)
        depth = path.count("/")
        if depth <= 2 and name in KEY_FILENAMES and path not in seen:
            prioritized.append(path)
            seen.add(path)

    # Spread remaining slots across top-level folders (up to 10 paths per folder)
    per_folder = Counter()
    for f in files:
        if len(prioritized) >= max_paths:
            break
        path = f.get("file_path", "")
        if path in seen:
            continue
        top = path.split("/", 1)[0] if "/" in path else "(root)"
        if per_folder[top] < 10:
            prioritized.append(path)
            seen.add(path)
            per_folder[top] += 1

    # Combine every section into one clean prompt-ready overview block
    lines = [
        f"Repository: {repo.get('owner')}/{repo.get('name')}",
        f"Branch: {repo.get('branch', 'unknown')}",
        f"Total Indexed Files: {repo.get('file_count', len(files))}",
        f"Total Chunks: {repo.get('chunk_count', 0)}",
        f"Languages: {lang_text or 'unknown'}",
        "",
        "Top-Level Directory Distribution:",
        *(folder_lines or ["- (empty)"]),
        "",
        f"Sample File Paths ({len(prioritized)} of {len(files)}):",
        *(f"- {p}" for p in prioritized),
    ]
    return "\n".join(lines)


def _priority_score(file_path: str) -> tuple[int, int, str]:
    """Assign a sorting priority so root README and manifests come first."""
    name = Path(file_path).name.lower()
    depth = file_path.count("/")

    # Rank 0: root README
    if name in ("readme.md", "readme") and depth == 0:
        return (0, depth, file_path)
    # Rank 1: top-level dependency/infra manifests
    if name in ("docker-compose.yml", "docker-compose.yaml", "go.mod", "pyproject.toml", "package.json", "requirements.txt") and depth <= 1:
        return (1, depth, file_path)
    # Rank 2: main application entry points
    if name in ("main.go", "main.py", "app.py", "server.py", "server.ts", "index.ts", "app.tsx", "main.tsx") and depth <= 3:
        return (2, depth, file_path)
    # Rank 3: other key files anywhere in the repo
    if name in KEY_FILENAMES:
        return (3, depth, file_path)
    # Rank 9: fallback
    return (9, depth, file_path)


def load_key_repo_files(
    repo: dict,
    max_files: int = 8,
    max_chars_per_file: int = 2400,
) -> list[Document]:
    """Safely read key architectural files (README, manifests, entry points)."""
    repo_path = repo.get("path")
    if not repo_path:
        return []

    # Resolve root repository folder on disk
    root_path = Path(repo_path).resolve()
    if not root_path.exists():
        return []

    # Pick only indexed files whose filename is in KEY_FILENAMES
    candidates = [
        f for f in repo.get("files", [])
        if Path(f.get("file_path", "")).name.lower() in KEY_FILENAMES
    ]
    # Sort so README -> manifests -> entry points appear first
    candidates.sort(key=lambda f: _priority_score(f.get("file_path", "")))

    docs = []
    # Read up to `max_files` highest-priority files safely
    for item in candidates[:max_files]:
        rel_path = item.get("file_path", "")
        target = (root_path / rel_path).resolve()

        # Security check: block path traversal outside repo root
        if not target.is_relative_to(root_path):
            continue
        # Skip missing files, directories, and symlinks
        if not target.exists() or not target.is_file() or target.is_symlink():
            continue
        # Skip secret or generated files
        if is_excluded_file(target.name):
            continue

        # Read raw bytes to check size cap and binary content
        raw = target.read_bytes()
        if len(raw) > 500 * 1024 or is_binary_bytes(raw[:4096]):
            continue

        # Decode UTF-8 and normalize line endings
        text = raw.decode("utf-8", errors="ignore").replace("\r\n", "\n").strip()
        if not text:
            continue

        # Trim very long files so prompts stay fast and focused
        snippet = text[:max_chars_per_file]
        end_line = snippet.count("\n") + 1
        # Wrap as a LangChain Document so it works seamlessly with format_docs & Sources
        docs.append(
            Document(
                page_content=snippet,
                metadata={
                    "repo_name": repo.get("name", ""),
                    "file_name": target.name,
                    "file_path": rel_path,
                    "language": item.get("language", "text"),
                    "chunk_index": -1,
                    "start_line": 1,
                    "end_line": end_line,
                },
            )
        )

    return docs
