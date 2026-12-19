import os
import re
import shutil
import stat
import subprocess
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv

# Always load backend/.env even if run from the project root
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Allow only safe characters in GitHub owner and repo names
SAFE_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")


def get_repos_dir() -> Path:
    """Return the folder where cloned repositories are stored."""
    repos_dir = Path(os.getenv("REPOS_DIR", "D:/codemind-data/repos"))
    repos_dir.mkdir(parents=True, exist_ok=True)
    return repos_dir


def validate_github_url(url: str) -> dict:
    """Validate a public GitHub URL and return clean repo details."""
    clean_url = url.strip()
    if not clean_url:
        raise ValueError("Repository URL cannot be empty.")

    parsed = urlparse(clean_url)

    # Allow only HTTPS links to github.com
    if parsed.scheme != "https":
        raise ValueError("Only https:// GitHub URLs are allowed.")

    if parsed.netloc.lower() not in ("github.com", "www.github.com"):
        raise ValueError("Only public github.com URLs are allowed.")

    # Extract owner and repo name from path (example: /owner/repo)
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2:
        raise ValueError("URL must look like https://github.com/owner/repo")

    owner = parts[0]
    repo = parts[1]

    # Remove optional .git ending
    if repo.endswith(".git"):
        repo = repo[:-4]

    # Block unsafe names and path traversal (like . or ..)
    if (
        not SAFE_NAME_PATTERN.match(owner)
        or not SAFE_NAME_PATTERN.match(repo)
        or owner in (".", "..")
        or repo in (".", "..")
        or ".." in owner
        or ".." in repo
    ):
        raise ValueError("Invalid GitHub owner or repository name.")

    repo_id = f"{owner}__{repo}".lower()
    clone_url = f"https://github.com/{owner}/{repo}.git"

    return {
        "repo_id": repo_id,
        "owner": owner,
        "name": repo,
        "clone_url": clone_url,
    }


def _make_writable_and_retry(func, path, exc):
    """On Windows, .git files are read-only. Make them writable before deleting."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def safe_remove_folder(folder: Path) -> None:
    """Safely delete a cloned repository folder on Windows."""
    if folder.exists():
        shutil.rmtree(folder, onexc=_make_writable_and_retry)


def get_folder_size_mb(folder: Path) -> float:
    """Return total folder size in megabytes (skips symbolic links)."""
    total_bytes = 0
    for root, dirs, files in os.walk(folder, followlinks=False):
        for filename in files:
            file_path = Path(root) / filename
            if not file_path.is_symlink():
                total_bytes += file_path.stat().st_size
    return round(total_bytes / (1024 * 1024), 2)


def get_default_branch(repo_path: Path, timeout_seconds: int = 15) -> str:
    """Detect the checked-out default branch name of a cloned repo."""
    result = subprocess.run(
        ["git", "-C", str(repo_path), "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )
    if result.returncode == 0:
        return result.stdout.strip()
    return "unknown"


def clone_repository(url: str, overwrite: bool = False) -> dict:
    """Safely clone a public GitHub repo with timeout and size limits."""
    info = validate_github_url(url)
    repos_dir = get_repos_dir().resolve()
    target_path = (repos_dir / info["repo_id"]).resolve()

    # Extra safety check: make sure target stays inside repos_dir
    if target_path.parent != repos_dir:
        raise ValueError("Unsafe destination path detected.")

    max_size_mb = float(os.getenv("MAX_REPO_SIZE_MB", "200"))
    timeout_seconds = int(os.getenv("GIT_CLONE_TIMEOUT_SECONDS", "120"))

    # Duplicate repository detection
    if target_path.exists():
        if not overwrite:
            return {
                **info,
                "path": str(target_path),
                "branch": get_default_branch(target_path),
                "size_mb": get_folder_size_mb(target_path),
                "status": "already_exists",
            }
        safe_remove_folder(target_path)

    # Stop git from asking for passwords on private/missing repos
    git_env = os.environ.copy()
    git_env["GIT_TERMINAL_PROMPT"] = "0"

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
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env=git_env,
        )
    except subprocess.TimeoutExpired:
        safe_remove_folder(target_path)
        raise RuntimeError(f"Git clone timed out after {timeout_seconds} seconds.")

    if result.returncode != 0:
        safe_remove_folder(target_path)
        error_msg = result.stderr.strip() or "Git clone failed."
        raise RuntimeError(f"Could not clone repository: {error_msg}")

    # Check repository size limit after cloning
    size_mb = get_folder_size_mb(target_path)
    if size_mb > max_size_mb:
        safe_remove_folder(target_path)
        raise ValueError(
            f"Repository is too large ({size_mb} MB). Limit is {max_size_mb} MB."
        )

    return {
        **info,
        "path": str(target_path),
        "branch": get_default_branch(target_path),
        "size_mb": size_mb,
        "status": "cloned",
    }
