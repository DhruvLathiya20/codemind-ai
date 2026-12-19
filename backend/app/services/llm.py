"""
Gemini LLM setup — matches your exact CampusX practice syntax.
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.output_parsers import StrOutputParser

# STEP 1: Load GOOGLE_API_KEY and GEMINI_MODEL from backend/.env
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def get_llm():
    # Read model name from .env (default: gemini-3.5-flash-lite)
    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    # Same exact syntax as your practice code
    # (ChatGoogleGenerativeAI reads GOOGLE_API_KEY automatically from .env)
    model = ChatGoogleGenerativeAI(
        model=model_name
    )

    return model


def get_parser():
    # Same exact parser as your practice code
    parser = StrOutputParser()
    return parser
