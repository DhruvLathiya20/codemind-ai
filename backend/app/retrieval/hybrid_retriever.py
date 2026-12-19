"""Hybrid search (Semantic + BM25 + RRF) written in simple, readable Python."""

import re
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from app.vectorstore.chroma_store import get_vectorstore

# Common English words that don't help keyword matching in code
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "explain", "file", "files", "for", "from", "how", "i", "in", "is", "it",
    "me", "of", "on", "or", "please", "project", "repo", "repository", "show",
    "tell", "that", "the", "this", "to", "what", "where", "which", "with",
    "work", "works", "you",
}


def tokenize_code(text: str) -> list:
    """Split text/code/paths into simple lowercase keywords."""
    # Example: "getUserById" -> "get User By Id"
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    raw_words = re.findall(r"[a-zA-Z0-9_]+", spaced.lower())

    keywords = []
    for word in raw_words:
        if len(word) > 1 and word not in STOP_WORDS:
            keywords.append(word)

        # Example: "clone_repository" -> also add "clone" and "repository"
        if "_" in word:
            for part in word.split("_"):
                if len(part) > 1 and part not in STOP_WORDS:
                    keywords.append(part)

    return keywords


def get_all_repo_chunks(repo_id: str) -> list:
    """Load all saved chunks of one repo from ChromaDB for BM25 keyword search."""
    vector_store = get_vectorstore(repo_id)
    data = vector_store.get(include=["documents", "metadatas"])

    texts = data.get("documents") or []
    metadatas = data.get("metadatas") or []

    docs = []
    for text, meta in zip(texts, metadatas):
        docs.append(Document(page_content=text, metadata=meta or {}))
    return docs


def bm25_search(chunks: list, query: str, k: int = 12) -> list:
    """Find chunks matching exact keywords (checks file path + language + code)."""
    if not chunks:
        return []

    query_words = tokenize_code(query)
    if not query_words:
        return []

    # Repeat file_path twice so filename matches rank higher
    tokenized_docs = []
    for doc in chunks:
        file_path = doc.metadata.get("file_path", "")
        language = doc.metadata.get("language", "")
        combined_text = f"{file_path} {file_path} {language} {doc.page_content}"
        tokenized_docs.append(tokenize_code(combined_text))

    # Build BM25 keyword index and score every chunk
    bm25 = BM25Okapi(tokenized_docs)
    scores = bm25.get_scores(query_words)

    # Sort chunk indices from highest score to lowest score
    best_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

    results = []
    for i in best_indices[:k]:
        if scores[i] > 0:
            results.append(chunks[i])
    return results


def _doc_key(doc: Document):
    """Unique id for a chunk so we don't keep duplicates."""
    meta = doc.metadata
    return (
        meta.get("file_path", ""),
        meta.get("chunk_index", -1),
        meta.get("start_line", -1),
    )


def reciprocal_rank_fusion(result_lists: list, k: int = 8, rrf_k: int = 60) -> list:
    """Merge semantic results and keyword results into one ranked list."""
    scores = {}
    docs_map = {}

    for results in result_lists:
        for rank, doc in enumerate(results, start=1):
            key = _doc_key(doc)
            docs_map[key] = doc
            scores[key] = scores.get(key, 0.0) + (1.0 / (rrf_k + rank))

    sorted_keys = sorted(scores, key=lambda key: scores[key], reverse=True)
    return [docs_map[key] for key in sorted_keys[:k]]


def hybrid_retrieve(repo_id: str, query: str, k: int = 8) -> list:
    """Combine semantic search (meaning) + BM25 search (exact words)."""
    fetch_k = max(k * 4, 24)

    # 1. Semantic search from ChromaDB
    vector_store = get_vectorstore(repo_id)
    semantic_docs = vector_store.similarity_search(query, k=fetch_k)

    # 2. Keyword search using BM25
    all_chunks = get_all_repo_chunks(repo_id)
    keyword_docs = bm25_search(all_chunks, query, k=fetch_k)

    # 3. Combine both lists using Reciprocal Rank Fusion
    if not keyword_docs:
        return semantic_docs[:k]

    return reciprocal_rank_fusion([semantic_docs, keyword_docs], k=k)
