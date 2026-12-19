"""Simple retriever helpers (CampusX LangChain style)."""

# Import our Hybrid Search function (Semantic + BM25 + RRF)
from app.retrieval.hybrid_retriever import hybrid_retrieve
# Import ChromaDB collection loader for basic semantic-only mode
from app.vectorstore.chroma_store import get_vectorstore


def retrieve_relevant_chunks(
    repo_id: str,
    question: str,
    k: int = 8,
    mode: str = "hybrid",
):
    """Fetch top-k relevant code chunks for a user question."""
    # Default: Hybrid Search combines meaning (vectors) + exact names (BM25)
    if mode == "hybrid":
        return hybrid_retrieve(repo_id, question, k=k)

    # Fallback: Basic LangChain semantic retriever (same as CampusX videos)
    vector_store = get_vectorstore(repo_id)
    retriever = vector_store.as_retriever(search_kwargs={"k": k})
    return retriever.invoke(question)


def format_line_label(metadata: dict) -> str:
    """Return a clean label like 'lines 10-25' when line numbers are known."""
    start_line = metadata.get("start_line", -1)
    end_line = metadata.get("end_line", -1)

    # Valid line range is positive and end_line >= start_line
    if start_line > 0 and end_line >= start_line:
        return f"lines {start_line}-{end_line}"
    return "lines unknown"


def format_docs(docs: list) -> str:
    """Combine retrieved Documents into one labeled text block for the LLM prompt."""
    formatted_parts = []

    # Label each snippet clearly so the LLM cites real file paths and line numbers
    for index, doc in enumerate(docs, start=1):
        file_path = doc.metadata.get("file_path", "unknown")
        line_label = format_line_label(doc.metadata)

        # Wrap snippet in markdown code fences with source header
        part = (
            f"[Source {index}] File: {file_path} ({line_label})\n"
            f"```\n{doc.page_content}\n```"
        )
        formatted_parts.append(part)

    # Separate every source block with a blank line
    return "\n\n".join(formatted_parts)


# Keep alias so any older import using format_context still works
format_context = format_docs


def build_sources(docs: list) -> list:
    """Convert LangChain Documents into simple JSON-friendly dicts for the UI."""
    sources = []

    for doc in docs:
        meta = doc.metadata
        sources.append(
            {
                "file_name": meta.get("file_name", "unknown"),
                "file_path": meta.get("file_path", "unknown"),
                "language": meta.get("language", "text"),
                "start_line": meta.get("start_line", -1),
                "end_line": meta.get("end_line", -1),
                "snippet": doc.page_content,
            }
        )

    return sources
