# os reads environment variables and modifies file permissions on Windows
import os
# re validates owner/repo names against unsafe characters
import re
# shutil deletes entire folder trees
import shutil
# stat provides the writable permission flag (S_IWRITE) for Windows .git cleanup
import stat
# subprocess runs the `git` CLI safely with timeouts
import subprocess
# Path handles filesystem paths cleanly across operating systems
from pathlib import Path
# urlparse splits a URL into scheme (https), domain (github.com), and path (/owner/repo)
from urllib.parse import urlparse
# load_dotenv reads settings from backend/.env
from dotenv import load_dotenv

# Always load backend/.env even if run from the project root
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Regex allowing only safe characters in GitHub owner and repository names
SAFE_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")


def get_repos_dir() -> Path:
    """Return the folder where cloned repositories are stored."""
    # Read REPOS_DIR from .env (default outside OneDrive for speed)
    repos_dir = Path(os.getenv("REPOS_DIR", "D:/codemind-data/repos"))
    # Create folder if it doesn't exist yet
    repos_dir.mkdir(parents=True, exist_ok=True)
    return repos_dir


def validate_github_url(url: str) -> dict:
    """Validate a public GitHub URL and return clean, safe repo metadata."""
    # Remove leading/trailing whitespace
    clean_url = url.strip()
    if not clean_url:
        raise ValueError("Repository URL cannot be empty.")

    # Parse URL into components
    parsed = urlparse(clean_url)

    # Security rule 1: only allow HTTPS (blocks file://, http://, ssh://, etc.)
    if parsed.scheme != "https":
        raise ValueError("Only https:// GitHub URLs are allowed.")

    # Security rule 2: only allow github.com domains
    if parsed.netloc.lower() not in ("github.com", "www.github.com"):
        raise ValueError("Only public github.com URLs are allowed.")

    # Split path like "/owner/repo/..." into non-empty segments
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2:
        raise ValueError("URL must look like https://github.com/owner/repo")

    # Take first two segments as GitHub owner and repository name
    owner = parts[0]
    repo = parts[1]

    # Strip optional ".git" ending so URLs normalize cleanly
    if repo.endswith(".git"):
        repo = repo[:-4]

    # Security rule 3: block path traversal (".", "..") and weird characters
    if (
        not SAFE_NAME_PATTERN.match(owner)
        or not SAFE_NAME_PATTERN.match(repo)
        or owner in (".", "..")
        or repo in (".", "..")
        or ".." in owner
        or ".." in repo
    ):
        raise ValueError("Invalid GitHub owner or repository name.")

    # Build a unique, lowercase folder/database ID like "octocat__hello-world"
    repo_id = f"{owner}__{repo}".lower()
    # Build a clean canonical HTTPS clone URL
    clone_url = f"https://github.com/{owner}/{repo}.git"

    return {
        "repo_id": repo_id,
        "owner": owner,
        "name": repo,
        "clone_url": clone_url,
    }


def _make_writable_and_retry(func, path, exc):
    """On Windows, .git object files are read-only — make them writable before deleting."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def safe_remove_folder(folder: Path) -> None:
    """Safely delete a cloned repository folder on Windows."""
    if folder.exists():
        # onexc calls _make_writable_and_retry when Windows blocks read-only .git deletion
        shutil.rmtree(folder, onexc=_make_writable_and_retry)


def get_folder_size_mb(folder: Path) -> float:
    """Calculate total folder size in MB while skipping symbolic links."""
    total_bytes = 0
    # Walk every subfolder without following symlinks (prevents infinite loops/escapes)
    for root, dirs, files in os.walk(folder, followlinks=False):
        for filename in files:
            file_path = Path(root) / filename
            # Only add sizes of real files (skip symlinks)
            if not file_path.is_symlink():
                total_bytes += file_path.stat().st_size
    # Convert bytes -> megabytes rounded to 2 decimal places
    return round(total_bytes / (1024 * 1024), 2)


def get_default_branch(repo_path: Path, timeout_seconds: int = 15) -> str:
    """Detect the checked-out default branch name (e.g., main or master)."""
    result = subprocess.run(
        ["git", "-C", str(repo_path), "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )
    # Return branch name if git succeeded, otherwise "unknown"
    if result.returncode == 0:
        return result.stdout.strip()
    return "unknown"


def clone_repository(url: str, overwrite: bool = False) -> dict:
    """Safely clone a public GitHub repo with timeout and size limits."""
    # Step 1: Validate and normalize the GitHub URL
    info = validate_github_url(url)
    # Resolve destination root and target repo folder
    repos_dir = get_repos_dir().resolve()
    target_path = (repos_dir / info["repo_id"]).resolve()

    # Security check: ensure target folder is strictly inside repos_dir
    if target_path.parent != repos_dir:
        raise ValueError("Unsafe destination path detected.")

    # Read safety limits from .env
    max_size_mb = float(os.getenv("MAX_REPO_SIZE_MB", "200"))
    timeout_seconds = int(os.getenv("GIT_CLONE_TIMEOUT_SECONDS", "120"))

    # Duplicate detection: reuse existing clone if overwrite=False
    if target_path.exists():
        if not overwrite:
            return {
                **info,
                "path": str(target_path),
                "branch": get_default_branch(target_path),
                "size_mb": get_folder_size_mb(target_path),
                "status": "already_exists",
            }
        # If overwrite=True, delete the old folder cleanly first
        safe_remove_folder(target_path)

    # Copy current env and stop git from hanging on password prompts for private repos
    git_env = os.environ.copy()
    git_env["GIT_TERMINAL_PROMPT"] = "0"

    # Build a safe shallow clone command (latest commit only, no submodules)
    command = [
        "git",
        "clone",
        "--depth",
        "1",
        "--no-recurse-submodules",
        "--",
        info["clone_url"],
        str(target_path),
    ]

    try:
        # Execute git clone with strict timeout
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env=git_env,
        )
    except subprocess.TimeoutExpired:
        # Clean up partial clone if timeout occurred
        safe_remove_folder(target_path)
        raise RuntimeError(f"Git clone timed out after {timeout_seconds} seconds.")

    # Clean up and raise readable error if git clone returned non-zero exit code
    if result.returncode != 0:
        safe_remove_folder(target_path)
        error_msg = result.stderr.strip() or "Git clone failed."
        raise RuntimeError(f"Could not clone repository: {error_msg}")

    # Enforce maximum repository size limit after cloning
    size_mb = get_folder_size_mb(target_path)
    if size_mb > max_size_mb:
        safe_remove_folder(target_path)
        raise ValueError(
            f"Repository is too large ({size_mb} MB). Limit is {max_size_mb} MB."
        )

    # Return full info dictionary for the next stage (file_loader.py)
    return {
        **info,
        "path": str(target_path),
        "branch": get_default_branch(target_path),
        "size_mb": size_mb,
        "status": "cloned",
    }
