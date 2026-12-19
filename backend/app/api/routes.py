from pathlib import Path
from fastapi import APIRouter, HTTPException, Query

from app.chains.rag_chain import ask_repository
from app.ingestion.github_loader import safe_remove_folder
from app.models.schemas import ChatRequest, ChatResponse, IndexRepoRequest
from app.processing.file_loader import is_binary_bytes, is_excluded_file
from app.services.chat_history import clear_history, load_history
from app.services.indexer import index_repository
from app.services.progress import get_progress
from app.services.repo_registry import delete_repo, get_repo, list_repos
from app.vectorstore.chroma_store import delete_repository_index

router = APIRouter(prefix="/api")


@router.get("/health")
def health_check():
    """Simple check to confirm the backend server is running."""
    return {"status": "ok", "service": "CodeMind AI"}


@router.get("/repos/progress")
def get_indexing_progress():
    """Return live progress for the active repository indexing job."""
    return get_progress()


@router.get("/repos")
def get_all_repos():
    """Return all indexed repositories (without the full file list)."""
    repos = []
    for repo in list_repos():
        summary = {k: v for k, v in repo.items() if k != "files"}
        repos.append(summary)
    return {"repos": repos}


@router.get("/repos/{repo_id}")
def get_single_repo(repo_id: str):
    """Return full metadata for one indexed repository."""
    repo = get_repo(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    return repo


@router.post("/repos/index")
def index_repo(payload: IndexRepoRequest):
    """Clone, filter, chunk, embed, and store a public GitHub repository."""
    try:
        summary = index_repository(payload.url, overwrite=payload.overwrite)
        return summary
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    except RuntimeError as err:
        raise HTTPException(status_code=500, detail=str(err))


@router.delete("/repos/{repo_id}")
def remove_repo(repo_id: str):
    """Delete a repository's clone, vectors, chat history, and metadata."""
    repo = get_repo(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")

    repo_path = repo.get("path")
    if repo_path:
        safe_remove_folder(Path(repo_path))

    delete_repository_index(repo_id)
    clear_history(repo_id)
    delete_repo(repo_id)
    return {"deleted": True, "repo_id": repo_id}


@router.get("/repos/{repo_id}/files")
def get_repo_files(repo_id: str):
    """Return the list of indexed source files for the file explorer."""
    repo = get_repo(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    return {"repo_id": repo_id, "files": repo.get("files", [])}


@router.get("/repos/{repo_id}/file")
def read_repo_file(
    repo_id: str,
    path: str = Query(..., description="Relative file path inside the repo"),
):
    """Safely read one indexed source file so the UI can display it."""
    repo = get_repo(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")

    root_path = Path(repo["path"]).resolve()
    target_path = (root_path / path).resolve()

    if not target_path.is_relative_to(root_path):
        raise HTTPException(status_code=400, detail="Invalid file path.")

    if not target_path.exists() or not target_path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")

    if target_path.is_symlink() or is_excluded_file(target_path.name):
        raise HTTPException(status_code=403, detail="Access to this file is blocked.")

    raw = target_path.read_bytes()
    if len(raw) > 500 * 1024 or is_binary_bytes(raw[:4096]):
        raise HTTPException(status_code=400, detail="File cannot be previewed.")

    return {
        "repo_id": repo_id,
        "file_path": target_path.relative_to(root_path).as_posix(),
        "content": raw.decode("utf-8", errors="ignore"),
    }


@router.get("/repos/{repo_id}/chat")
def get_chat_history(repo_id: str):
    """Return saved conversation history for one repository."""
    if not get_repo(repo_id):
        raise HTTPException(status_code=404, detail="Repository not found.")
    return {"repo_id": repo_id, "messages": load_history(repo_id)}


@router.post("/repos/{repo_id}/chat", response_model=ChatResponse)
def chat_with_repo(repo_id: str, payload: ChatRequest):
    """Ask a natural-language question about an indexed repository."""
    if not get_repo(repo_id):
        raise HTTPException(status_code=404, detail="Repository not found.")

    try:
        result = ask_repository(
            repo_id=repo_id,
            question=payload.question,
            k=payload.k,
            use_history=True,
        )
        return result
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=500, detail=str(err))


@router.delete("/repos/{repo_id}/chat")
def reset_chat_history(repo_id: str):
    """Clear saved chat history for one repository."""
    if not get_repo(repo_id):
        raise HTTPException(status_code=404, detail="Repository not found.")
    clear_history(repo_id)
    return {"cleared": True, "repo_id": repo_id}
