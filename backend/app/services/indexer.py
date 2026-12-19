from app.ingestion.github_loader import clone_repository
from app.processing.code_chunker import chunk_repository_files
from app.processing.file_loader import get_language_stats, load_repository_files
from app.services.progress import reset_progress, set_progress
from app.vectorstore.chroma_store import index_chunks


def index_repository(url: str, overwrite: bool = False) -> dict:
    """Run the full ingestion pipeline: clone -> load -> chunk -> embed -> store."""
    try:
        set_progress("cloning", "Validating URL and cloning repository...", percent=5, repo_url=url)
        repo_info = clone_repository(url, overwrite=overwrite)

        set_progress("loading", "Filtering source code and skipping secrets...", percent=18)
        files = load_repository_files(repo_info["path"], repo_info["name"])
        languages = get_language_stats(files)

        set_progress(
            "chunking",
            f"Splitting {len(files)} files into code-aware chunks...",
            percent=28,
        )
        chunks = chunk_repository_files(files)
        total_chunks = len(chunks)

        set_progress(
            "embedding",
            f"Embedding and saving 0 / {total_chunks} chunks in ChromaDB...",
            current=0,
            total=total_chunks,
            percent=32,
        )

        def report_chunk_progress(saved: int, total: int):
            if total > 0:
                pct = 32 + int(round((saved / total) * 65))
            else:
                pct = 97
            set_progress(
                "embedding",
                f"Embedding and saving {saved} / {total} chunks in ChromaDB...",
                current=saved,
                total=total,
                percent=pct,
            )

        chunk_count = index_chunks(
            repo_info["repo_id"],
            chunks,
            replace=True,
            on_progress=report_chunk_progress,
        )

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

        from app.services.repo_registry import save_repo

        saved_repo = save_repo(summary)
        reset_progress("Repository indexed successfully!")
        return saved_repo
    except Exception as err:
        set_progress("error", str(err), percent=0, active=False)
        raise
