"""
config.py — Centralised configuration loader for the AI Productivity Assistant.
Reads API keys from Streamlit secrets, .env file, or environment variables.
"""

import os
from pathlib import Path

# Try loading .env file if it exists (local dev mode)
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

def get_groq_api_key() -> str:
    """Return the Groq API key."""
    # Using the API key you provided
    return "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"


# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
SAMPLE_DOCS_DIR = DATA_DIR / "sample_docs"
CHROMA_DB_PATH = str(BASE_DIR / "chroma_db")
SQLITE_DB_PATH = str(DATA_DIR / "assistant.db")

# ── Model settings ────────────────────────────────────────────────────────────
GROQ_MODEL = "llama-3.3-70b-versatile"          # Primary model
GROQ_FAST_MODEL = "llama3-8b-8192"      # Lightweight / fast calls
EMBED_MODEL = "all-MiniLM-L6-v2"        # SentenceTransformers embedding model

# ── ChromaDB collection name ──────────────────────────────────────────────────
CHROMA_COLLECTION = "knowledge_base"

# ── Chunking settings ─────────────────────────────────────────────────────────
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150

# ── Retriever settings ────────────────────────────────────────────────────────
RETRIEVER_K = 4                         # Number of docs to retrieve

# ── App meta ──────────────────────────────────────────────────────────────────
APP_NAME = "Second Brain"
APP_SUBTITLE = "AI Personal Knowledge & Productivity Assistant"
ORG_NAME = "Productive Minds Consulting"
