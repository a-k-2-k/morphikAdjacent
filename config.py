import os

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
MODEL = "claude-opus-4-6"
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")

# Chunking
CHUNK_SIZE = 1000  # characters
CHUNK_OVERLAP = 200

# Retrieval defaults
DEFAULT_K = 4
DEFAULT_MIN_SCORE = 0.0
