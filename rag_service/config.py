# """Settings. Everything can be overridden with environment variables (or your .env file)."""
# import os
# from pathlib import Path

# try:  # optional: lets the pure-Python tests run in environments without the AI packages
#     from dotenv import load_dotenv

#     load_dotenv()
# except ImportError:
#     pass

# ROOT = Path(__file__).resolve().parent.parent
# DOCS_DIR = ROOT / "rag_service" / "docs"
# CACHE_DIR = ROOT / ".rag_cache"

# # Embedding model names change over time. List what your key can use with:
# #   python -m rag_service.list_models
# EMBED_MODEL = (os.getenv("GEMINI_EMBED_MODEL") or "gemini-embedding-001").strip()

# CHUNK_SIZE = int(os.getenv("RAG_CHUNK_SIZE", "500"))
# CHUNK_OVERLAP = int(os.getenv("RAG_CHUNK_OVERLAP", "100"))
# TOP_K = int(os.getenv("RAG_TOP_K", "5"))

# # 0 = as repeatable as possible. If answers look odd, try GEMINI_TEMPERATURE=1 in .env.
# TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", "0"))
"""Settings. Everything can be overridden with environment variables (or your .env file)."""
import os
from pathlib import Path

try:  # optional: lets the pure-Python tests run in environments without the AI packages
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "rag_service" / "docs"
# Where embeddings are cached. In a container with a read-only filesystem, point this at a writable folder.
CACHE_DIR = Path(os.getenv("RAG_CACHE_DIR") or ROOT / ".rag_cache")

# Embedding model names change over time. List what your key can use with:
#   python -m rag_service.list_models
EMBED_MODEL = (os.getenv("GEMINI_EMBED_MODEL") or "gemini-embedding-001").strip()

CHUNK_SIZE = int(os.getenv("RAG_CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("RAG_CHUNK_OVERLAP", "100"))
TOP_K = int(os.getenv("RAG_TOP_K", "5"))

# 0 = as repeatable as possible. If answers look odd, try GEMINI_TEMPERATURE=1 in .env.
TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", "0"))
