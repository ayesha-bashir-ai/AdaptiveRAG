"""
Centralized configuration. Reads everything from environment variables
(loaded from .env via python-dotenv) so no secrets are hardcoded.
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # LLM
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "anthropic").lower()
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    # Embeddings
    EMBEDDING_PROVIDER: str = os.getenv("EMBEDDING_PROVIDER", "local").lower()

    # Web search fallback
    TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "")

    # Vector store
    CHROMA_PERSIST_DIR: str = os.getenv("CHROMA_PERSIST_DIR", "./vectorstore")
    COLLECTION_NAME: str = os.getenv("COLLECTION_NAME", "pdf_docs")

    # Retrieval / self-correction
    RETRIEVAL_K: int = int(os.getenv("RETRIEVAL_K", 4))
    RELEVANCE_THRESHOLD: float = float(os.getenv("RELEVANCE_THRESHOLD", 0.6))

    # Server
    BACKEND_HOST: str = os.getenv("BACKEND_HOST", "0.0.0.0")
    BACKEND_PORT: int = int(os.getenv("BACKEND_PORT", 8000))
    BACKEND_URL: str = os.getenv("BACKEND_URL", "http://localhost:8000")

    UPLOAD_DIR: str = "./data/uploads"


settings = Settings()
