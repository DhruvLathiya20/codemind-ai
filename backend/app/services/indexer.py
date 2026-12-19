from app.ingestion.github_loader import clone_repository
from app.processing.code_chunker import chunk_repository_files
from app.processing.file_loader import get_language_stats, load_repository_files
from app.services.repo_registry import save_repo
from app.vectorstore.chroma_store import index_chunks


def index_repository(url: str, overwrite: bool = False) -> dict:
    """Run the full ingestion pipeline: clone -> load -> chunk -> embed -> store."""
    repo_info = clone_repository(url, overwrite=overwrite)
    files = load_repository_files(repo_info["path"], repo_info["name"])
    languages = get_language_stats(files)
    chunks = chunk_repository_files(files)
    chunk_count = index_chunks(repo_info["repo_id"], chunks, replace=True)

    # Save light file metadata for the UI file explorer
    file_list = [
        {
            "file_name": f["file_name"],
            "file_path": f["file_path"],
            "language": f["language"],
            "size_kb": f["size_kb"],
        }
        for f in files
    ]

    summary = {
        "repo_id": repo_info["repo_id"],
        "owner": repo_info["owner"],
        "name": repo_info["name"],
        "clone_url": repo_info["clone_url"],
        "path": repo_info["path"],
        "branch": repo_info["branch"],
        "size_mb": repo_info["size_mb"],
        "file_count": len(files),
        "chunk_count": chunk_count,
        "languages": languages,
        "status": repo_info["status"],
        "files": file_list,
    }

    return save_repo(summary)
