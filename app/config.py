"""Settings from the environment (.env locally, Secrets on Streamlit Cloud).

Streamlit Cloud exposes top-level secrets as environment variables, so the same
os.getenv calls work in both places.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _setting(name: str, default: str = "") -> str:
    """Environment first; then Streamlit secrets, as a fallback in case the host
    does not mirror them into the environment."""
    value = os.getenv(name)
    if value:
        return value
    try:
        import streamlit as st

        return str(st.secrets.get(name, default))
    except Exception:  # no secrets file, or not running under Streamlit
        return default


LLM_PROVIDER = _setting("LLM_PROVIDER", "gemini").strip().lower()
GEMINI_API_KEY = _setting("GEMINI_API_KEY")
GEMINI_MODEL = _setting("GEMINI_MODEL", "gemini-3.5-flash-lite")
OLLAMA_MODEL = _setting("OLLAMA_MODEL", "qwen2.5-coder:7b")
OLLAMA_HOST = _setting("OLLAMA_HOST", "http://localhost:11434")

# Questions one browser session may ask on the hosted demo (protects the API quota).
MAX_QUESTIONS_PER_SESSION = int(_setting("MAX_QUESTIONS_PER_SESSION", "20"))
# Questions all visitors together may ask per 10 minutes (a page reload resets the
# per-session count, so this is what actually caps API usage).
MAX_QUESTIONS_PER_10_MIN = int(_setting("MAX_QUESTIONS_PER_10_MIN", "60"))

# The developer page is being redesigned: it shows only where this is set (locally),
# not on the public site.
SHOW_DEV_PAGE = _setting("SHOW_DEV_PAGE", "false").strip().lower() in ("1", "true", "yes")
# Longer questions are refused: nobody needs more, and it caps the tokens one request can cost.
MAX_QUESTION_CHARS = 300
