"""Build real repository structure and key architectural file context."""

from collections import Counter
from pathlib import Path
from langchain_core.documents import Document

from app.processing.file_loader import is_binary_bytes, is_excluded_file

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

# Priority filenames for architecture / overview answers (lowercase)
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
    """Detect broad questions about project architecture, stack, or structure."""
    lower = question.lower()
    return any(keyword in lower for keyword in OVERVIEW_KEYWORDS)


def build_repo_tree_summary(repo: dict, max_paths: int = 120) -> str:
    """Build a compact real summary of the repo's stats, folders, and key files."""
    files = repo.get("files", [])
    languages = repo.get("languages", {})
    lang_text = ", ".join(
        f"{lang}: {count}"
        for lang, count in sorted(languages.items(), key=lambda x: -x[1])
    )

    folder_counts = Counter()
    for f in files:
        path = f.get("file_path", "")
        if "/" in path:
            top = path.split("/", 1)[0]
            folder_counts[f"{top}/"] += 1
        else:
            folder_counts["(root)"] += 1

    folder_lines = [
        f"- {folder}: {count} files"
        for folder, count in folder_counts.most_common(20)
    ]

    # Pick important shallow files first, then spread across folders
    prioritized = []
    seen = set()

    for f in files:
        path = f.get("file_path", "")
        name = Path(path).name.lower()
        depth = path.count("/")
        if depth <= 2 and name in KEY_FILENAMES and path not in seen:
            prioritized.append(path)
            seen.add(path)

    # Add representative paths from each top-level folder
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
    """Lower tuple = higher architectural priority."""
    name = Path(file_path).name.lower()
    depth = file_path.count("/")

    if name in ("readme.md", "readme") and depth == 0:
        return (0, depth, file_path)
    if name in ("docker-compose.yml", "docker-compose.yaml", "go.mod", "pyproject.toml", "package.json", "requirements.txt") and depth <= 1:
        return (1, depth, file_path)
    if name in ("main.go", "main.py", "app.py", "server.py", "server.ts", "index.ts", "app.tsx", "main.tsx") and depth <= 3:
        return (2, depth, file_path)
    if name in KEY_FILENAMES:
        return (3, depth, file_path)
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

    root_path = Path(repo_path).resolve()
    if not root_path.exists():
        return []

    candidates = [
        f for f in repo.get("files", [])
        if Path(f.get("file_path", "")).name.lower() in KEY_FILENAMES
    ]
    candidates.sort(key=lambda f: _priority_score(f.get("file_path", "")))

    docs = []
    for item in candidates[:max_files]:
        rel_path = item.get("file_path", "")
        target = (root_path / rel_path).resolve()

        if not target.is_relative_to(root_path):
            continue
        if not target.exists() or not target.is_file() or target.is_symlink():
            continue
        if is_excluded_file(target.name):
            continue

        raw = target.read_bytes()
        if len(raw) > 500 * 1024 or is_binary_bytes(raw[:4096]):
            continue

        text = raw.decode("utf-8", errors="ignore").replace("\r\n", "\n").strip()
        if not text:
            continue

        snippet = text[:max_chars_per_file]
        end_line = snippet.count("\n") + 1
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
