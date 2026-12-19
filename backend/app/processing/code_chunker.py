"""Code-aware text splitting using LangChain (CampusX style)."""

from langchain_core.documents import Document
from langchain_text_splitters import Language, RecursiveCharacterTextSplitter

# Map our language names to LangChain's built-in code separators
LANGUAGE_MAP = {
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


def create_splitter(language: str, chunk_size: int = 1200, chunk_overlap: int = 150):
    """Create a language-aware splitter (falls back to normal recursive splitter)."""
    lc_language = LANGUAGE_MAP.get(language)

    if lc_language is not None:
        return RecursiveCharacterTextSplitter.from_language(
            language=lc_language,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

    # For css, sql, json, yaml, etc.
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )


def find_line_numbers(full_text: str, chunk_text: str, search_from: int):
    """Find (start_line, end_line) of a chunk inside the original file."""
    start_index = full_text.find(chunk_text, search_from)

    if start_index == -1:
        start_index = full_text.find(chunk_text)

    if start_index == -1:
        return -1, -1, search_from

    start_line = full_text.count("\n", 0, start_index) + 1
    end_line = start_line + chunk_text.count("\n")
    next_search_from = start_index + 1
    return start_line, end_line, next_search_from


def chunk_file(file_data: dict, chunk_size: int = 1200, chunk_overlap: int = 150):
    """Split one source file into LangChain Document objects with metadata."""
    # Step 1: Pick the right splitter for this programming language
    splitter = create_splitter(file_data["language"], chunk_size, chunk_overlap)

    # Step 2: Split file content into text chunks
    full_text = file_data["content"]
    text_chunks = splitter.split_text(full_text)

    # Step 3: Wrap each chunk in a LangChain Document with metadata
    documents = []
    search_from = 0

    for index, chunk_text in enumerate(text_chunks):
        start_line, end_line, search_from = find_line_numbers(
            full_text,
            chunk_text,
            search_from,
        )

        doc = Document(
            page_content=chunk_text,
            metadata={
                "repo_name": file_data["repo_name"],
                "file_name": file_data["file_name"],
                "file_path": file_data["file_path"],
                "language": file_data["language"],
                "extension": file_data["extension"],
                "chunk_index": index,
                "start_line": start_line,
                "end_line": end_line,
            },
        )
        documents.append(doc)

    return documents


def chunk_repository_files(files: list, chunk_size: int = 1200, chunk_overlap: int = 150):
    """Split every loaded file in a repository into LangChain Documents."""
    all_documents = []

    for file_data in files:
        file_docs = chunk_file(file_data, chunk_size, chunk_overlap)
        all_documents.extend(file_docs)

    return all_documents
