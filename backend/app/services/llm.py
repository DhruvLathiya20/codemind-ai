import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

# Always load backend/.env even if the script is run from the project root
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def get_llm():
    """Return a configured Gemini chat model using values from backend/.env."""
    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing. Please add it to backend/.env")

    model = ChatGoogleGenerativeAI(
        model=model_name,
        api_key=api_key,
    )
    return model


def extract_text(response) -> str:
    """Pull plain text out of a LangChain message response."""
    content = response.content

    if isinstance(content, str):
        return content

    parts = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
        elif isinstance(block, str):
            parts.append(block)
    return "".join(parts).strip()
