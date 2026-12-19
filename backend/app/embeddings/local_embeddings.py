"""Local Hugging Face embeddings in simple CampusX-style LangChain code."""

# os reads EMBEDDING_MODEL from environment variables
import os
# Path builds a reliable path to backend/.env
from pathlib import Path
# load_dotenv loads values from backend/.env
from dotenv import load_dotenv
# HuggingFaceEmbeddings downloads/runs sentence-transformers models locally
from langchain_huggingface import HuggingFaceEmbeddings

# Step 1: Load settings from backend/.env
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Keep one model instance in RAM so we don't reload it on every query
_embedding_model = None


def get_embeddings():
    """Load and return the local CPU embedding model (100% free & offline)."""
    # Use the module-level cached variable
    global _embedding_model

    # Load model only the first time this function is called
    if _embedding_model is None:
        # Read model name from .env (default: all-MiniLM-L6-v2, ~90 MB, 384-dim)
        model_name = os.getenv(
            "EMBEDDING_MODEL",
            "sentence-transformers/all-MiniLM-L6-v2",
        )

        # Create the LangChain embedding object running on CPU
        _embedding_model = HuggingFaceEmbeddings(
            model_name=model_name,
            # Force CPU inference (no NVIDIA GPU required)
            model_kwargs={"device": "cpu"},
            encode_kwargs={
                # Normalize vectors to length 1 so cosine similarity is accurate
                "normalize_embeddings": True,
                # Embed 64 chunks per batch for better throughput
                "batch_size": 64,
            },
        )

    # Return the cached embedding model
    return _embedding_model
