"""Local ChromaDB vector store written in simple CampusX LangChain style."""

import os
import re
from pathlib import Path
import chromadb
from dotenv import load_dotenv
from langchain_chroma import Chroma

from app.embeddings.local_embeddings import get_embeddings

# Step 1: Load CHROMA_DB_DIR from backend/.env
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Keep one database client open (faster than reopening SQLite every time)
# Note: chromadb.PersistentClient is a function in ChromaDB 1.5+, so no type hint here
_chroma_client = None


def get_chroma_dir() -> Path:
    """Folder where ChromaDB saves vectors on disk (outside OneDrive)."""
    chroma_dir = Path(os.getenv("CHROMA_DB_DIR", "D:/codemind-data/chroma"))
    chroma_dir.mkdir(parents=True, exist_ok=True)
    return chroma_dir


def make_collection_name(repo_id: str) -> str:
    """Create one safe collection name per repository so repos never mix."""
    clean = re.sub(r"[^a-zA-Z0-9_-]", "_", repo_id.lower()).strip("_-")
    name = f"repo_{clean}"
    return name[:63]


def _get_client():
    """Return the local persistent ChromaDB client."""
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.PersistentClient(path=str(get_chroma_dir()))
    return _chroma_client


def get_vectorstore(repo_id: str) -> Chroma:
    """Step 2: Open one repository's isolated ChromaDB collection."""
    embeddings = get_embeddings()
    client = _get_client()
    collection_name = make_collection_name(repo_id)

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
    existing_names = [col.name for col in client.list_collections()]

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
    if replace:
        delete_repository_index(repo_id)

    total = len(chunks)
    if total == 0:
        if on_progress:
            on_progress(0, 0)
        return 0

    vector_store = get_vectorstore(repo_id)
    saved = 0

    # Save chunks batch by batch so RAM stays low and UI progress updates
    for start in range(0, total, batch_size):
        batch = chunks[start : start + batch_size]
        vector_store.add_documents(batch)
        saved = saved + len(batch)

        if on_progress:
            on_progress(saved, total)

    return total


def search_chunks(repo_id: str, query: str, k: int = 8) -> list:
    """Step 4: Find the top-k most similar chunks using vector search."""
    vector_store = get_vectorstore(repo_id)
    results = vector_store.similarity_search(query, k=k)
    return results


def list_collections() -> list:
    """List all repository collections saved in ChromaDB."""
    client = _get_client()
    return [col.name for col in client.list_collections()]
