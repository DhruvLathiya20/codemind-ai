from langchain_core.documents import Document
from langchain_text_splitters import Language, RecursiveCharacterTextSplitter

# Map our language names to LangChain's built-in code splitters
LANGUAGE_TO_SPLITTER = {
    "python": Language.PYTHON,
    "javascript": Language.JS,
    "typescript": Language.TS,
    "java": Language.JAVA,
    "c": Language.C,
    "cpp": Language.CPP,
    "go": Language.GO,
    "php": Language.PHP,
    "ruby": Language.RUBY,
    "html": Language.HTML,
    "markdown": Language.MARKDOWN,
}


def get_splitter(
    language: str,
    chunk_size: int = 1200,
    chunk_overlap: int = 150,
) -> RecursiveCharacterTextSplitter:
    """Return a code-aware splitter for supported languages, or a safe fallback."""
    lc_language = LANGUAGE_TO_SPLITTER.get(language)

    if lc_language is not None:
        return RecursiveCharacterTextSplitter.from_language(
            language=lc_language,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

    # Fallback splitter for css, sql, json, yaml, etc.
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )


def find_line_range(full_text: str, chunk_text: str, search_from: int) -> tuple[int, int, int]:
    """Find 1-based (start_line, end_line) for a chunk inside the original file."""
    start_idx = full_text.find(chunk_text, search_from)

    # Retry from the start if overlap shifted the match
    if start_idx == -1:
        start_idx = full_text.find(chunk_text)

    if start_idx == -1:
        return -1, -1, search_from

    start_line = full_text.count("\n", 0, start_idx) + 1
    end_line = start_line + chunk_text.count("\n")
    next_search_from = start_idx + 1
    return start_line, end_line, next_search_from


def chunk_file(
    file_data: dict,
    chunk_size: int = 1200,
    chunk_overlap: int = 150,
) -> list[Document]:
    """Split one loaded source file into LangChain Documents with metadata."""
    content = file_data["content"]
    splitter = get_splitter(file_data["language"], chunk_size, chunk_overlap)
    pieces = splitter.split_text(content)

    chunks = []
    search_from = 0

    for index, piece in enumerate(pieces):
        start_line, end_line, search_from = find_line_range(content, piece, search_from)

        metadata = {
            "repo_name": file_data["repo_name"],
            "file_name": file_data["file_name"],
            "file_path": file_data["file_path"],
            "language": file_data["language"],
            "extension": file_data["extension"],
            "chunk_index": index,
            "start_line": start_line,
            "end_line": end_line,
        }

        chunks.append(Document(page_content=piece, metadata=metadata))

    return chunks


def chunk_repository_files(
    files: list[dict],
    chunk_size: int = 1200,
    chunk_overlap: int = 150,
) -> list[Document]:
    """Split all loaded repository files into chunks."""
    all_chunks = []
    for file_data in files:
        file_chunks = chunk_file(file_data, chunk_size, chunk_overlap)
        all_chunks.extend(file_chunks)
    return all_chunks
