from langchain_core.documents import Document

from app.retrieval.hybrid_retriever import hybrid_retrieve
from app.vectorstore.chroma_store import get_vectorstore


def retrieve_relevant_chunks(
    repo_id: str,
    question: str,
    k: int = 5,
    mode: str = "hybrid",
) -> list[Document]:
    """Fetch top-k code chunks using hybrid (BM25 + semantic) or semantic search."""
    if mode == "hybrid":
        return hybrid_retrieve(repo_id, question, k=k)

    store = get_vectorstore(repo_id)
    retriever = store.as_retriever(search_kwargs={"k": k})
    return retriever.invoke(question)


def format_line_label(metadata: dict) -> str:
    """Format a readable line range like 'lines 10-25' if available."""
    start_line = metadata.get("start_line", -1)
    end_line = metadata.get("end_line", -1)

    if start_line > 0 and end_line >= start_line:
        return f"lines {start_line}-{end_line}"
    return "lines unknown"


def format_context(chunks: list[Document]) -> str:
    """Combine retrieved code chunks into a clear labeled context block."""
    sections = []
    for index, chunk in enumerate(chunks, start=1):
        meta = chunk.metadata
        file_path = meta.get("file_path", "unknown")
        line_label = format_line_label(meta)
        sections.append(
            f"[Source {index}] File: {file_path} ({line_label})\n"
            f"```\n{chunk.page_content}\n```"
        )
    return "\n\n".join(sections)


def build_sources(chunks: list[Document]) -> list[dict]:
    """Return structured source references to show alongside AI answers."""
    sources = []
    for chunk in chunks:
        meta = chunk.metadata
        sources.append(
            {
                "file_name": meta.get("file_name", "unknown"),
                "file_path": meta.get("file_path", "unknown"),
                "language": meta.get("language", "text"),
                "start_line": meta.get("start_line", -1),
                "end_line": meta.get("end_line", -1),
                "snippet": chunk.page_content,
            }
        )
    return sources
