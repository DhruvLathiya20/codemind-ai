import os
import re
from pathlib import Path
import chromadb
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document

from app.embeddings.local_embeddings import get_embeddings

# Always load backend/.env even if run from the project root
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def get_chroma_dir() -> Path:
    """Return the local ChromaDB folder (outside OneDrive)."""
    chroma_dir = Path(os.getenv("CHROMA_DB_DIR", "D:/codemind-data/chroma"))
    chroma_dir.mkdir(parents=True, exist_ok=True)
    return chroma_dir


def make_collection_name(repo_id: str) -> str:
    """Turn a repo_id into a valid, safe ChromaDB collection name."""
    clean = re.sub(r"[^a-zA-Z0-9_-]", "_", repo_id.lower()).strip("_-")
    name = f"repo_{clean}"
    # ChromaDB collection names must stay within 512 chars
    return name[:63]


def _get_client() -> chromadb.PersistentClient:
    """Return a local persistent ChromaDB client."""
    return chromadb.PersistentClient(path=str(get_chroma_dir()))


def get_vectorstore(repo_id: str) -> Chroma:
    """Open the isolated ChromaDB collection for one repository."""
    return Chroma(
        client=_get_client(),
        collection_name=make_collection_name(repo_id),
        embedding_function=get_embeddings(),
    )


def delete_repository_index(repo_id: str) -> bool:
    """Delete one repository's vector collection. Return True if it existed."""
    client = _get_client()
    collection_name = make_collection_name(repo_id)
    existing = [c.name for c in client.list_collections()]

    if collection_name in existing:
        client.delete_collection(collection_name)
        return True
    return False


def index_chunks(
    repo_id: str,
    chunks: list[Document],
    replace: bool = True,
    batch_size: int = 100,
) -> int:
    """Save code chunks into this repository's isolated ChromaDB collection."""
    if replace:
        delete_repository_index(repo_id)

    if not chunks:
        return 0

    store = get_vectorstore(repo_id)

    # Insert in small batches so memory stays low
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        store.add_documents(batch)

    return len(chunks)


def search_chunks(repo_id: str, query: str, k: int = 5) -> list[Document]:
    """Find the top-k most similar code chunks inside one repository."""
    store = get_vectorstore(repo_id)
    return store.similarity_search(query, k=k)


def list_collections() -> list[str]:
    """Return names of all stored ChromaDB collections."""
    client = _get_client()
    return [c.name for c in client.list_collections()]
