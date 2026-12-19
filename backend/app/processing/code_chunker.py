"""Code-aware text splitting using LangChain (CampusX style)."""

# Document wraps a text chunk together with its metadata dictionary
from langchain_core.documents import Document
# Language enum tells LangChain which syntax separators belong to each language
# RecursiveCharacterTextSplitter splits text smartly along functions/classes/paragraphs
from langchain_text_splitters import Language, RecursiveCharacterTextSplitter

# Map our normalized language names to LangChain's built-in Language enum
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
    # Check if LangChain has dedicated code separators for this language
    lc_language = LANGUAGE_MAP.get(language)

    if lc_language is not None:
        # Use code-aware separators (e.g., splits Python at class/def boundaries)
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


def find_line_numbers(full_text: str, chunk_text: str, search_from: int):
    """Find 1-based (start_line, end_line) for a chunk inside the original file."""
    # Search starting near the previous chunk so duplicate lines match in order
    start_index = full_text.find(chunk_text, search_from)

    # Retry from the beginning if chunk overlap shifted the match
    if start_index == -1:
        start_index = full_text.find(chunk_text)

    # Return -1 if exact match couldn't be determined (ChromaDB prefers ints over None)
    if start_index == -1:
        return -1, -1, search_from

    # Count newlines before start_index to compute the 1-based starting line number
    start_line = full_text.count("\n", 0, start_index) + 1
    # Add number of newlines inside the chunk to compute the ending line number
    end_line = start_line + chunk_text.count("\n")
    # Move search cursor slightly forward for the next overlapping chunk
    next_search_from = start_index + 1
    return start_line, end_line, next_search_from


def chunk_file(file_data: dict, chunk_size: int = 1200, chunk_overlap: int = 150):
    """Split one source file into LangChain Document objects with metadata."""
    # Step 1: Pick the right splitter for this programming language
    splitter = create_splitter(file_data["language"], chunk_size, chunk_overlap)

    # Step 2: Split full file text into smaller overlapping string chunks
    full_text = file_data["content"]
    text_chunks = splitter.split_text(full_text)

    # Step 3: Wrap each chunk in a LangChain Document with full metadata
    documents = []
    search_from = 0

    for index, chunk_text in enumerate(text_chunks):
        # Compute reliable line range for citations in the UI
        start_line, end_line, search_from = find_line_numbers(
            full_text,
            chunk_text,
            search_from,
        )

        # Create the Document object that ChromaDB will embed and store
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

    # Chunk each source file and extend the master list
    for file_data in files:
        file_docs = chunk_file(file_data, chunk_size, chunk_overlap)
        all_documents.extend(file_docs)

    return all_documents
