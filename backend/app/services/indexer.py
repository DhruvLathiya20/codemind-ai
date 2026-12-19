# Step 1: Safe GitHub URL validation & shallow clone
from app.ingestion.github_loader import clone_repository
# Step 2: Code-aware LangChain chunking with line numbers
from app.processing.code_chunker import chunk_repository_files
# Step 3: File discovery, secret/binary filtering, and language counting
from app.processing.file_loader import get_language_stats, load_repository_files
# Step 4: Live progress tracker polled by the React frontend
from app.services.progress import reset_progress, set_progress
# Step 5: Save chunk vectors into an isolated ChromaDB collection
from app.vectorstore.chroma_store import index_chunks


def index_repository(url: str, overwrite: bool = False) -> dict:
    """Run the full ingestion pipeline: clone -> load -> chunk -> embed -> store."""
    try:
        # Stage 1: Validate URL and clone repository into D:/codemind-data/repos
        set_progress("cloning", "Validating URL and cloning repository...", percent=5, repo_url=url)
        repo_info = clone_repository(url, overwrite=overwrite)

        # Stage 2: Walk cloned folder, skip secrets/binaries, read supported code files
        set_progress("loading", "Filtering source code and skipping secrets...", percent=18)
        files = load_repository_files(repo_info["path"], repo_info["name"])
        # Count how many files belong to each programming language
        languages = get_language_stats(files)

        # Stage 3: Split source files into LangChain Document chunks with line metadata
        set_progress(
            "chunking",
            f"Splitting {len(files)} files into code-aware chunks...",
            percent=28,
        )
        chunks = chunk_repository_files(files)
        total_chunks = len(chunks)

        # Stage 4: Prepare progress bar before embedding starts
        set_progress(
            "embedding",
            f"Embedding and saving 0 / {total_chunks} chunks in ChromaDB...",
            current=0,
            total=total_chunks,
            percent=32,
        )

        # Callback function called by chroma_store.py after each batch is saved
        def report_chunk_progress(saved: int, total: int):
            # Map chunk saving progress cleanly from 32% to 97%
            if total > 0:
                pct = 32 + int(round((saved / total) * 65))
            else:
                pct = 97
            # Update global progress dict so frontend sees exact chunk counts
            set_progress(
                "embedding",
                f"Embedding and saving {saved} / {total} chunks in ChromaDB...",
                current=saved,
                total=total,
                percent=pct,
            )

        # Generate local embeddings and store all chunks inside this repo's collection
        chunk_count = index_chunks(
            repo_info["repo_id"],
            chunks,
            replace=True,
            on_progress=report_chunk_progress,
        )

        # Build a lightweight file list (no file content) for the UI File Explorer
        file_list = [
            {
                "file_name": f["file_name"],
                "file_path": f["file_path"],
                "language": f["language"],
                "size_kb": f["size_kb"],
            }
            for f in files
        ]

        # Build the complete repository summary stored in repos.json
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

        # Import here to keep module dependencies simple
        from app.services.repo_registry import save_repo

        # Save summary into D:/codemind-data/repos.json
        saved_repo = save_repo(summary)
        # Mark progress as 100% done
        reset_progress("Repository indexed successfully!")
        # Return summary to FastAPI
        return saved_repo
    except Exception as err:
        # Record error state so the UI stops spinning cleanly
        set_progress("error", str(err), percent=0, active=False)
        # Re-raise so FastAPI sends the proper HTTP error status
        raise
