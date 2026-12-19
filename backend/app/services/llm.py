"""LLM setup written in simple, beginner-friendly (CampusX) LangChain style."""

import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI

# Step 1: Load API key and settings from backend/.env
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def get_llm():
    """Create and return the Gemini chat model."""
    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing. Add it to backend/.env")

    # Same style as CampusX:
    # model = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")
    model = ChatGoogleGenerativeAI(
        model=model_name,
        api_key=api_key,
    )
    return model


def get_parser():
    """Return LangChain's string parser to turn AI messages into plain text."""
    return StrOutputParser()


def extract_text(response) -> str:
    """Convert any LangChain response (string or list of blocks) to plain text."""
    content = response.content if hasattr(response, "content") else response

    if isinstance(content, str):
        return content.strip()

    # Sometimes Gemini returns a list of dicts like [{"type": "text", "text": "..."}]
    text_parts = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            text_parts.append(block.get("text", ""))
        elif isinstance(block, str):
            text_parts.append(block)

    return "".join(text_parts).strip()
