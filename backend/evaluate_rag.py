"""Simple local retrieval benchmark comparing semantic vs. hybrid (BM25 + RRF)."""

# sys lets us add backend/ to Python's import path when running this file directly
import sys
# Path finds the folder containing this script
from pathlib import Path
# Document creates sample code chunks for the benchmark
from langchain_core.documents import Document

# Allow running directly as: python backend/evaluate_rag.py
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Import our retriever and ChromaDB helpers
from app.retrieval.retriever import retrieve_relevant_chunks
from app.vectorstore.chroma_store import delete_repository_index, index_chunks

# Temporary isolated ChromaDB collection name (deleted automatically in finally block)
BENCHMARK_REPO_ID = "eval__codemind_benchmark"

# Small realistic mini-repository of 6 code chunks across different files
SAMPLE_DOCS = [
    Document(
        page_content="def login_user(email: str, password: str): return verify_bcrypt_hash(email, password)",
        metadata={"file_path": "auth/login.py", "chunk_index": 0, "start_line": 1},
    ),
    Document(
        page_content="TOKEN_EXPIRE_MINUTES = 60\nAUTH_ERROR_CODE = 'E_AUTH_4019'",
        metadata={"file_path": "auth/constants.py", "chunk_index": 0, "start_line": 1},
    ),
    Document(
        page_content="def create_db_session(): engine = create_engine(DATABASE_URL); return Session(engine)",
        metadata={"file_path": "db/connection.py", "chunk_index": 0, "start_line": 1},
    ),
    Document(
        page_content="@router.post('/api/repos/index')\ndef index_repo(payload): return index_repository(payload.url)",
        metadata={"file_path": "api/routes.py", "chunk_index": 0, "start_line": 1},
    ),
    Document(
        page_content="def safe_remove_folder(path): shutil.rmtree(path, onexc=make_writable)",
        metadata={"file_path": "ingestion/cleanup.py", "chunk_index": 0, "start_line": 1},
    ),
    Document(
        page_content="def get_embeddings(): return HuggingFaceEmbeddings(model_name='all-MiniLM-L6-v2')",
        metadata={"file_path": "embeddings/local.py", "chunk_index": 0, "start_line": 1},
    ),
]

# Pairs of (question, expected_file_path) covering both meanings and exact identifiers
TEST_CASES = [
    ("how do users authenticate with email and password?", "auth/login.py"),
    ("E_AUTH_4019", "auth/constants.py"),
    ("where is the database engine created?", "db/connection.py"),
    ("/api/repos/index", "api/routes.py"),
    ("delete read only folder on windows", "ingestion/cleanup.py"),
    ("all-MiniLM-L6-v2", "embeddings/local.py"),
]


def evaluate_mode(mode: str) -> dict:
    """Compute Hit@1, Hit@3, and MRR for a given retrieval mode."""
    # Count how many queries placed the right file at rank #1
    hit_at_1 = 0
    # Count how many queries placed the right file anywhere in top 3
    hit_at_3 = 0
    # Sum of reciprocal ranks (1/1 for rank 1, 1/2 for rank 2, 1/3 for rank 3)
    rr_sum = 0.0

    for query, expected_file in TEST_CASES:
        # Retrieve top 3 files for this test query
        results = retrieve_relevant_chunks(BENCHMARK_REPO_ID, query, k=3, mode=mode)
        paths = [doc.metadata.get("file_path") for doc in results]

        # Check Hit@1
        if paths and paths[0] == expected_file:
            hit_at_1 += 1

        # Check Hit@3 and add reciprocal rank
        if expected_file in paths:
            hit_at_3 += 1
            rank = paths.index(expected_file) + 1
            rr_sum += 1.0 / rank

    total = len(TEST_CASES)
    # Return averaged metrics rounded nicely
    return {
        "mode": mode,
        "hit_at_1": round(hit_at_1 / total, 2),
        "hit_at_3": round(hit_at_3 / total, 2),
        "mrr": round(rr_sum / total, 3),
    }


def main():
    """Index benchmark chunks, run both modes, print scores, and clean up."""
    try:
        # Store the 6 sample chunks inside the temporary benchmark collection
        index_chunks(BENCHMARK_REPO_ID, SAMPLE_DOCS, replace=True)
        print("Running local retrieval evaluation (6 queries)...\n")

        # Compare semantic-only vs hybrid (semantic + BM25 + RRF)
        for mode in ("semantic", "hybrid"):
            scores = evaluate_mode(mode)
            print(
                f"Mode: {scores['mode']:8s} | "
                f"Hit@1: {scores['hit_at_1']:.2f} | "
                f"Hit@3: {scores['hit_at_3']:.2f} | "
                f"MRR: {scores['mrr']:.3f}"
            )
    finally:
        # Always remove the temporary benchmark collection afterwards
        delete_repository_index(BENCHMARK_REPO_ID)


# Run main() only when executed directly from the terminal
if __name__ == "__main__":
    main()
