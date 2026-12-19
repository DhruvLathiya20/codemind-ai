"""Local Hugging Face embeddings in simple CampusX-style LangChain code."""

import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_huggingface import HuggingFaceEmbeddings

# Step 1: Load settings from backend/.env
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Keep one model object in RAM so we don't reload it on every question
_embedding_model = None


def get_embeddings():
    """Load and return the local CPU embedding model (free & offline)."""
    global _embedding_model

    if _embedding_model is None:
        model_name = os.getenv(
            "EMBEDDING_MODEL",
            "sentence-transformers/all-MiniLM-L6-v2",
        )

        # Turn text/code into 384-number vectors locally on CPU
        _embedding_model = HuggingFaceEmbeddings(
            model_name=model_name,
            model_kwargs={"device": "cpu"},
            encode_kwargs={
                "normalize_embeddings": True,
                "batch_size": 64,
            },
        )

    return _embedding_model
