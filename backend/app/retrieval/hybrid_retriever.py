import re
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from app.vectorstore.chroma_store import get_vectorstore


def tokenize_code(text: str) -> list[str]:
    """Split code and text into lowercase keyword tokens."""
    return re.findall(r"[a-zA-Z0-9_]+", text.lower())


def get_all_repo_chunks(repo_id: str) -> list[Document]:
    """Read all stored chunks for one repository from ChromaDB."""
    store = get_vectorstore(repo_id)
    data = store.get(include=["documents", "metadatas"])

    docs = []
    texts = data.get("documents") or []
    metadatas = data.get("metadatas") or []

    for text, meta in zip(texts, metadatas):
        docs.append(Document(page_content=text, metadata=meta or {}))
    return docs


def bm25_search(chunks: list[Document], query: str, k: int = 8) -> list[Document]:
    """Rank chunks using exact keyword matching (BM25)."""
    if not chunks:
        return []

    query_tokens = tokenize_code(query)
    if not query_tokens:
        return []

    corpus = [tokenize_code(chunk.page_content) for chunk in chunks]
    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(query_tokens)

    # Sort chunk indices from highest score to lowest score
    ranked_indices = sorted(
        range(len(scores)),
        key=lambda idx: scores[idx],
        reverse=True,
    )

    results = []
    for idx in ranked_indices[:k]:
        if scores[idx] > 0:
            results.append(chunks[idx])
    return results


def _chunk_key(doc: Document) -> tuple:
    """Create a simple unique key so duplicate chunks merge cleanly."""
    meta = doc.metadata
    return (
        meta.get("file_path", ""),
        meta.get("chunk_index", -1),
        meta.get("start_line", -1),
    )


def reciprocal_rank_fusion(
    result_lists: list[list[Document]],
    k: int = 5,
    rrf_k: int = 60,
) -> list[Document]:
    """Combine multiple ranked lists using Reciprocal Rank Fusion (RRF)."""
    scores: dict[tuple, float] = {}
    docs_by_key: dict[tuple, Document] = {}

    for results in result_lists:
        for rank, doc in enumerate(results, start=1):
            key = _chunk_key(doc)
            docs_by_key[key] = doc
            scores[key] = scores.get(key, 0.0) + 1.0 / (rrf_k + rank)

    ranked_keys = sorted(scores, key=lambda key: scores[key], reverse=True)
    return [docs_by_key[key] for key in ranked_keys[:k]]


def hybrid_retrieve(repo_id: str, query: str, k: int = 5) -> list[Document]:
    """Combine ChromaDB semantic search + BM25 keyword search using RRF."""
    fetch_k = max(k * 2, 8)
    store = get_vectorstore(repo_id)

    semantic_hits = store.similarity_search(query, k=fetch_k)
    all_chunks = get_all_repo_chunks(repo_id)
    keyword_hits = bm25_search(all_chunks, query, k=fetch_k)

    if not keyword_hits:
        return semantic_hits[:k]

    return reciprocal_rank_fusion([semantic_hits, keyword_hits], k=k)
