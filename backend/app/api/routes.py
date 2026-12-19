# Path helps us safely handle file paths across Windows/Mac/Linux
from pathlib import Path
# APIRouter groups endpoints; HTTPException returns clean error codes; Query reads ?param=...
from fastapi import APIRouter, HTTPException, Query

# Import our RAG chain function to answer questions about a repository
from app.chains.rag_chain import ask_repository
# Helper that deletes cloned repo folders safely on Windows (handles read-only .git files)
from app.ingestion.github_loader import safe_remove_folder
# Pydantic models that validate request/response JSON
from app.models.schemas import ChatRequest, ChatResponse, IndexRepoRequest
# Security helpers to block binary and secret files in the file viewer endpoint
from app.processing.file_loader import is_binary_bytes, is_excluded_file
# Helpers to load and clear saved chat messages for one repository
from app.services.chat_history import clear_history, load_history
# End-to-end indexing pipeline: clone -> filter -> chunk -> embed -> ChromaDB -> registry
from app.services.indexer import index_repository
# Helper returning the live indexing progress dict for the UI progress bar
from app.services.progress import get_progress
# Helpers to save/list/read/delete repository metadata inside repos.json
from app.services.repo_registry import delete_repo, get_repo, list_repos
# Helper to delete one repository's isolated vector collection from ChromaDB
from app.vectorstore.chroma_store import delete_repository_index

# Every route defined below will automatically start with "/api"
router = APIRouter(prefix="/api")


@router.get("/health")
def health_check():
    """Simple check used by the frontend to show Online/Offline status."""
    # Return a small JSON object confirming the server is alive
    return {"status": "ok", "service": "CodeMind AI"}


# IMPORTANT: This route must stay ABOVE "/repos/{repo_id}" so "progress" isn't treated as a repo_id
@router.get("/repos/progress")
def get_indexing_progress():
    """Return live progress (stage, percent, current/total chunks) while indexing."""
    # Read and return a copy of the in-memory progress dictionary
    return get_progress()


@router.get("/repos")
def get_all_repos():
    """Return a summary list of all indexed repositories for the sidebar."""
    # Prepare an empty list for lightweight repo summaries
    repos = []
    # Loop through every saved repo (already sorted newest first)
    for repo in list_repos():
        # Copy all fields EXCEPT "files" so the sidebar response stays small and fast
        summary = {k: v for k, v in repo.items() if k != "files"}
        # Add this summary to our response list
        repos.append(summary)
    # Return all summaries inside a JSON object
    return {"repos": repos}


@router.get("/repos/{repo_id}")
def get_single_repo(repo_id: str):
    """Return full metadata (including file list) for one indexed repository."""
    # Look up the repository inside repos.json
    repo = get_repo(repo_id)
    # Return HTTP 404 if this repo_id does not exist
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    # Return the full repository metadata dictionary
    return repo


@router.post("/repos/index")
def index_repo(payload: IndexRepoRequest):
    """Clone, filter, chunk, embed, and store a public GitHub repository."""
    try:
        # Run the complete ingestion pipeline using the URL from the request body
        summary = index_repository(payload.url, overwrite=payload.overwrite)
        # Return the indexed repository summary to the frontend
        return summary
    except ValueError as err:
        # Bad URL or repo limit exceeded -> HTTP 400 (Bad Request)
        raise HTTPException(status_code=400, detail=str(err))
    except RuntimeError as err:
        # Git clone failure / timeout / unexpected runtime error -> HTTP 500
        raise HTTPException(status_code=500, detail=str(err))


@router.delete("/repos/{repo_id}")
def remove_repo(repo_id: str):
    """Delete a repository's clone, vectors, chat history, and metadata."""
    # Confirm the repository exists before deleting anything
    repo = get_repo(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")

    # Delete the cloned source code folder from D:/codemind-data/repos
    repo_path = repo.get("path")
    if repo_path:
        safe_remove_folder(Path(repo_path))

    # Delete this repository's isolated ChromaDB vector collection
    delete_repository_index(repo_id)
    # Delete this repository's saved chat history JSON file
    clear_history(repo_id)
    # Delete this repository's entry from repos.json
    delete_repo(repo_id)
    # Confirm deletion succeeded
    return {"deleted": True, "repo_id": repo_id}


@router.get("/repos/{repo_id}/files")
def get_repo_files(repo_id: str):
    """Return the list of indexed source files for the File Explorer tab."""
    # Look up the repository record
    repo = get_repo(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    # Return the stored file list (empty list if missing)
    return {"repo_id": repo_id, "files": repo.get("files", [])}


@router.get("/repos/{repo_id}/file")
def read_repo_file(
    repo_id: str,
    # Read ?path=src/app.py from the URL query string
    path: str = Query(..., description="Relative file path inside the repo"),
):
    """Safely read one source file so the UI can preview its code."""
    # Look up the repository metadata
    repo = get_repo(repo_id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")

    # Resolve the repository root folder to an absolute path
    root_path = Path(repo["path"]).resolve()
    # Combine root + requested relative path and resolve any ".." tricks
    target_path = (root_path / path).resolve()

    # Security check: block path traversal attempts like "../../Windows/win.ini"
    if not target_path.is_relative_to(root_path):
        raise HTTPException(status_code=400, detail="Invalid file path.")

    # Confirm the target exists and is a real file (not a folder)
    if not target_path.exists() or not target_path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")

    # Security check: block symlinks and secret files (.env, .pem, .key, etc.)
    if target_path.is_symlink() or is_excluded_file(target_path.name):
        raise HTTPException(status_code=403, detail="Access to this file is blocked.")

    # Read raw bytes first so we can check size and binary content safely
    raw = target_path.read_bytes()
    # Reject files larger than 500 KB or files containing binary null bytes
    if len(raw) > 500 * 1024 or is_binary_bytes(raw[:4096]):
        raise HTTPException(status_code=400, detail="File cannot be previewed.")

    # Return the clean relative path and UTF-8 decoded file text
    return {
        "repo_id": repo_id,
        "file_path": target_path.relative_to(root_path).as_posix(),
        "content": raw.decode("utf-8", errors="ignore"),
    }


@router.get("/repos/{repo_id}/chat")
def get_chat_history(repo_id: str):
    """Return all saved chat messages for one repository."""
    # Return 404 if the repository doesn't exist
    if not get_repo(repo_id):
        raise HTTPException(status_code=404, detail="Repository not found.")
    # Load and return the JSON chat history list
    return {"repo_id": repo_id, "messages": load_history(repo_id)}


@router.post("/repos/{repo_id}/chat", response_model=ChatResponse)
def chat_with_repo(repo_id: str, payload: ChatRequest):
    """Ask a natural-language question about an indexed repository."""
    # Return 404 if the repository doesn't exist
    if not get_repo(repo_id):
        raise HTTPException(status_code=404, detail="Repository not found.")

    try:
        # Call our CampusX-style LangChain RAG chain
        result = ask_repository(
            repo_id=repo_id,
            question=payload.question,
            k=payload.k,
            use_history=True,
        )
        # FastAPI automatically validates result against ChatResponse
        return result
    except ValueError as err:
        # Empty/invalid question -> HTTP 400
        raise HTTPException(status_code=400, detail=str(err))
    except Exception as err:
        # LLM/database/network error -> HTTP 500
        raise HTTPException(status_code=500, detail=str(err))


@router.delete("/repos/{repo_id}/chat")
def reset_chat_history(repo_id: str):
    """Clear all saved chat history for one repository."""
    # Return 404 if the repository doesn't exist
    if not get_repo(repo_id):
        raise HTTPException(status_code=404, detail="Repository not found.")
    # Remove the repo's chat history JSON file
    clear_history(repo_id)
    # Confirm history was cleared
    return {"cleared": True, "repo_id": repo_id}
