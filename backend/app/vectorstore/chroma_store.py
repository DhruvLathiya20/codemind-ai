"""Local ChromaDB vector store written in simple CampusX LangChain style."""

# os reads CHROMA_DB_DIR from environment variables
import os
# re sanitizes repo_id into a valid ChromaDB collection name
import re
# Path manages folder paths cleanly on Windows
from pathlib import Path
# chromadb is the local persistent vector database library
import chromadb
# load_dotenv loads settings from backend/.env
from dotenv import load_dotenv
# Chroma is LangChain's wrapper around chromadb
from langchain_chroma import Chroma

# Import our cached local CPU embedding model
from app.embeddings.local_embeddings import get_embeddings

# Step 1: Load CHROMA_DB_DIR from backend/.env
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Keep one database client open (faster than reopening SQLite on every batch)
# Note: chromadb.PersistentClient is a factory function in ChromaDB 1.5+, so no type hint here
_chroma_client = None


def get_chroma_dir() -> Path:
    """Return folder where ChromaDB stores vectors on disk (outside OneDrive)."""
    # Read CHROMA_DB_DIR from .env (default: D:/codemind-data/chroma)
    chroma_dir = Path(os.getenv("CHROMA_DB_DIR", "D:/codemind-data/chroma"))
    # Create the folder if it doesn't exist yet
    chroma_dir.mkdir(parents=True, exist_ok=True)
    return chroma_dir


def make_collection_name(repo_id: str) -> str:
    """Create one safe collection name per repository so repos never mix."""
    # Allow only letters, numbers, underscores, and dashes
    clean = re.sub(r"[^a-zA-Z0-9_-]", "_", repo_id.lower()).strip("_-")
    # Prefix with "repo_" so names always start with an alphanumeric character
    name = f"repo_{clean}"
    # Keep name short (ChromaDB enforces strict collection naming length limits)
    return name[:63]


def _get_client():
    """Return the cached local persistent ChromaDB client."""
    global _chroma_client
    # Create the SQLite-backed ChromaDB client only once
    if _chroma_client is None:
        _chroma_client = chromadb.PersistentClient(path=str(get_chroma_dir()))
    return _chroma_client


def get_vectorstore(repo_id: str) -> Chroma:
    """Step 2: Open one repository's isolated ChromaDB collection."""
    # Load cached local embedding model
    embeddings = get_embeddings()
    # Get cached persistent database client
    client = _get_client()
    # Map repo_id to its own isolated collection name
    collection_name = make_collection_name(repo_id)

    # Wrap the collection inside LangChain's Chroma class
    vector_store = Chroma(
        client=client,
        collection_name=collection_name,
        embedding_function=embeddings,
    )
    return vector_store


def delete_repository_index(repo_id: str) -> bool:
    """Delete one repository's vectors from ChromaDB."""
    client = _get_client()
    collection_name = make_collection_name(repo_id)
    # Get all currently stored collection names
    existing_names = [col.name for col in client.list_collections()]

    # Delete the collection only if it exists
    if collection_name in existing_names:
        client.delete_collection(collection_name)
        return True
    return False


def index_chunks(
    repo_id: str,
    chunks: list,
    replace: bool = True,
    batch_size: int = 128,
    on_progress=None,
) -> int:
    """Step 3: Save Document chunks into ChromaDB in small batches."""
    # Delete old vectors first when re-indexing so duplicates never pile up
    if replace:
        delete_repository_index(repo_id)

    total = len(chunks)
    # Handle empty repositories gracefully
    if total == 0:
        if on_progress:
            on_progress(0, 0)
        return 0

    # Open the isolated collection for this repository
    vector_store = get_vectorstore(repo_id)
    saved = 0

    # Save chunks batch by batch so RAM stays low and UI progress updates smoothly
    for start in range(0, total, batch_size):
        # Slice out the next batch of up to `batch_size` Documents
        batch = chunks[start : start + batch_size]
        # Embed each chunk locally and insert into ChromaDB
        vector_store.add_documents(batch)
        # Update running counter
        saved = saved + len(batch)

        # Notify indexer.py so GET /api/repos/progress updates live
        if on_progress:
            on_progress(saved, total)

    return total


def search_chunks(repo_id: str, query: str, k: int = 8) -> list:
    """Step 4: Find the top-k most similar chunks using vector search."""
    vector_store = get_vectorstore(repo_id)
    # Convert query to an embedding and return the k closest stored chunks
    results = vector_store.similarity_search(query, k=k)
    return results


def list_collections() -> list:
    """Return the names of all repository collections stored in ChromaDB."""
    client = _get_client()
    return [col.name for col in client.list_collections()]
