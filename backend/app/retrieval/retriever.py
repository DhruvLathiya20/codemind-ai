"""Simple retriever helpers (CampusX LangChain style)."""

from app.retrieval.hybrid_retriever import hybrid_retrieve
from app.vectorstore.chroma_store import get_vectorstore


def retrieve_relevant_chunks(
    repo_id: str,
    question: str,
    k: int = 8,
    mode: str = "hybrid",
):
    """Fetch top-k relevant code chunks for a user question."""
    if mode == "hybrid":
        return hybrid_retrieve(repo_id, question, k=k)

    # Basic LangChain semantic retriever (same as CampusX videos):
    vector_store = get_vectorstore(repo_id)
    retriever = vector_store.as_retriever(search_kwargs={"k": k})
    return retriever.invoke(question)


def format_line_label(metadata: dict) -> str:
    """Return a clean label like 'lines 10-25' if line numbers are available."""
    start_line = metadata.get("start_line", -1)
    end_line = metadata.get("end_line", -1)

    if start_line > 0 and end_line >= start_line:
        return f"lines {start_line}-{end_line}"
    return "lines unknown"


def format_docs(docs: list) -> str:
    """Combine retrieved Documents into one labeled text block for the prompt."""
    formatted_parts = []

    for index, doc in enumerate(docs, start=1):
        file_path = doc.metadata.get("file_path", "unknown")
        line_label = format_line_label(doc.metadata)

        part = (
            f"[Source {index}] File: {file_path} ({line_label})\n"
            f"```\n{doc.page_content}\n```"
        )
        formatted_parts.append(part)

    return "\n\n".join(formatted_parts)


# Keep alias so existing imports continue to work
format_context = format_docs


def build_sources(docs: list) -> list:
    """Convert LangChain Documents into simple dicts for the frontend UI."""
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
