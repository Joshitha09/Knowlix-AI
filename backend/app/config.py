import os
from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class Settings(BaseSettings):
    APP_NAME: str = "Knowlix AI Backend"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # Supabase Configuration
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_ANON_KEY: str = os.getenv("SUPABASE_ANON_KEY", "")
    SUPABASE_SERVICE_ROLE_KEY: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    
    # AI Credentials — Groq (primary LLM) + Gemini (kept for embeddings fallback)
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")   # optional, for embeddings only
    
    # ChromaDB Vector Store
    CHROMA_PERSIST_DIRECTORY: str = os.getenv(
        "CHROMA_PERSIST_DIRECTORY", 
        str(BASE_DIR / "data" / "chroma")
    )
    
    # RAG Tuning
    TOP_K: int = int(os.getenv("TOP_K", "10"))          # retrieve more chunks for richer context
    SIMILARITY_THRESHOLD: float = float(os.getenv("SIMILARITY_THRESHOLD", "0.05"))
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 150
    MAX_FILE_SIZE_MB: int = 50
    
    # Dev mode flag for testing without external services
    DEV_MODE: bool = os.getenv("DEV_MODE", "false").lower() in ("true", "1", "yes")

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
