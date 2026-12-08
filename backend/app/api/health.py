import logging
from datetime import datetime
from fastapi import APIRouter
from app.models.schemas import HealthResponse
from app.database import get_supabase_client
from app.vectorstore.chromadb_client import chroma_manager
from app.config import settings

logger = logging.getLogger("knowlix.health")
router = APIRouter()

@router.get("/health", response_model=HealthResponse)
def health_check():
    """
    Health check endpoint returning platform connectivity and service status.
    """
    supabase = get_supabase_client()
    supabase_connected = supabase is not None
    
    chroma_ok = False
    try:
        if chroma_manager.collection:
            chroma_ok = True
    except Exception:
        chroma_ok = False

    ai_configured = bool(settings.GEMINI_API_KEY and "your-google" not in settings.GEMINI_API_KEY)

    return HealthResponse(
        status="healthy",
        supabase_connected=supabase_connected,
        chromadb_available=chroma_ok,
        ai_configured=ai_configured,
        timestamp=datetime.utcnow().isoformat() + "Z"
    )
