import logging
from typing import Optional
from supabase import create_client, Client
from app.config import settings

logger = logging.getLogger("knowlix.database")

_supabase_client: Optional[Client] = None

def get_supabase_client() -> Optional[Client]:
    """
    Returns the Supabase admin client initialized with the Service Role Key
    or Anon Key.
    """
    global _supabase_client
    if _supabase_client is not None:
        return _supabase_client

    url = settings.SUPABASE_URL
    key = settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_ANON_KEY

    if not url or not key or "your-supabase" in url:
        logger.warning("Supabase credentials not configured or using placeholders. Database operating in local memory/fallback mode.")
        return None

    try:
        _supabase_client = create_client(url, key)
        logger.info("Supabase client successfully initialized.")
        return _supabase_client
    except Exception as e:
        logger.error(f"Failed to initialize Supabase client: {e}")
        return None

# Local memory store fallback for offline testing or development
class InMemoryStore:
    def __init__(self):
        self.users = {}
        self.documents = {}
        self.chunks = {}
        self.conversations = {}
        self.messages = {}

    def clear(self):
        self.users.clear()
        self.documents.clear()
        self.chunks.clear()
        self.conversations.clear()
        self.messages.clear()

memory_store = InMemoryStore()
