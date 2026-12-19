"""Hybrid search (Semantic + BM25 + RRF) written in simple, readable Python."""

# re helps split code identifiers (camelCase/snake_case) into clean search tokens
import re
# Document wraps each retrieved text chunk and its metadata
from langchain_core.documents import Document
# BM25Okapi scores exact keyword matches (great for function/class/endpoint names)
from rank_bm25 import BM25Okapi

# Opens this repository's isolated ChromaDB collection
from app.vectorstore.chroma_store import get_vectorstore

# Common English words that add noise to keyword matching in source code
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "explain", "file", "files", "for", "from", "how", "i", "in", "is", "it",
    "me", "of", "on", "or", "please", "project", "repo", "repository", "show",
    "tell", "that", "the", "this", "to", "what", "where", "which", "with",
    "work", "works", "you",
}


def tokenize_code(text: str) -> list:
    """Split text, code, and file paths into useful lowercase keywords."""
    # Insert spaces inside camelCase words: "getUserById" -> "get User By Id"
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    # Extract alphanumeric + underscore words and convert to lowercase
    raw_words = re.findall(r"[a-zA-Z0-9_]+", spaced.lower())

    keywords = []
    for word in raw_words:
        # Keep words longer than 1 character that aren't stopwords
        if len(word) > 1 and word not in STOP_WORDS:
            keywords.append(word)

        # Also split snake_case: "clone_repository" -> add "clone" and "repository"
        if "_" in word:
            for part in word.split("_"):
                if len(part) > 1 and part not in STOP_WORDS:
                    keywords.append(part)

    return keywords


def get_all_repo_chunks(repo_id: str) -> list:
    """Load all saved chunks of one repo from ChromaDB for BM25 keyword search."""
    # Open the isolated collection for this repository
    vector_store = get_vectorstore(repo_id)
    # Fetch stored text contents and metadata (no need to pull heavy vectors!)
    data = vector_store.get(include=["documents", "metadatas"])

    texts = data.get("documents") or []
    metadatas = data.get("metadatas") or []

    # Rebuild LangChain Document objects so BM25 matches the same format as ChromaDB
    docs = []
    for text, meta in zip(texts, metadatas):
        docs.append(Document(page_content=text, metadata=meta or {}))
    return docs


def bm25_search(chunks: list, query: str, k: int = 12) -> list:
    """Find chunks matching exact keywords (checks file path + language + code)."""
    if not chunks:
        return []

    # Convert the user's question into clean keyword tokens
    query_words = tokenize_code(query)
    if not query_words:
        return []

    # Build tokenized corpus (repeat file_path twice so filename matches rank higher!)
    tokenized_docs = []
    for doc in chunks:
        file_path = doc.metadata.get("file_path", "")
        language = doc.metadata.get("language", "")
        combined_text = f"{file_path} {file_path} {language} {doc.page_content}"
        tokenized_docs.append(tokenize_code(combined_text))

    # Build BM25 index in memory and compute a keyword score for every chunk
    bm25 = BM25Okapi(tokenized_docs)
    scores = bm25.get_scores(query_words)

    # Sort chunk indices from highest BM25 score to lowest
    best_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

    # Keep only top-k chunks that actually had a positive keyword match
    results = []
    for i in best_indices[:k]:
        if scores[i] > 0:
            results.append(chunks[i])
    return results


def _doc_key(doc: Document):
    """Build a unique tuple key for a chunk so duplicate results merge cleanly."""
    meta = doc.metadata
    return (
        meta.get("file_path", ""),
        meta.get("chunk_index", -1),
        meta.get("start_line", -1),
    )


def reciprocal_rank_fusion(result_lists: list, k: int = 8, rrf_k: int = 60) -> list:
    """Merge semantic results and keyword results into one ranked list using RRF."""
    # Maps chunk key -> combined RRF score
    scores = {}
    # Maps chunk key -> actual Document object
    docs_map = {}

    # Walk through each ranking list (semantic list + BM25 list)
    for results in result_lists:
        # Rank starts at 1 (rank 1 gets highest score contribution)
        for rank, doc in enumerate(results, start=1):
            key = _doc_key(doc)
            docs_map[key] = doc
            # Standard RRF formula: higher rank = larger score boost
            scores[key] = scores.get(key, 0.0) + (1.0 / (rrf_k + rank))

    # Sort merged keys by highest combined score
    sorted_keys = sorted(scores, key=lambda key: scores[key], reverse=True)
    # Return the top-k unique Documents
    return [docs_map[key] for key in sorted_keys[:k]]


def hybrid_retrieve(repo_id: str, query: str, k: int = 8) -> list:
    """Combine semantic search (meaning) + BM25 search (exact words)."""
    # Fetch a larger pool from each retriever before fusing them together
    fetch_k = max(k * 4, 24)

    # Step 1: Semantic search from ChromaDB vectors
    vector_store = get_vectorstore(repo_id)
    semantic_docs = vector_store.similarity_search(query, k=fetch_k)

    # Step 2: Keyword search using BM25 (checks paths + identifiers + code)
    all_chunks = get_all_repo_chunks(repo_id)
    keyword_docs = bm25_search(all_chunks, query, k=fetch_k)

    # If no keyword matched at all, return top semantic results directly
    if not keyword_docs:
        return semantic_docs[:k]

    # Step 3: Merge both ranked lists with Reciprocal Rank Fusion
    return reciprocal_rank_fusion([semantic_docs, keyword_docs], k=k)
