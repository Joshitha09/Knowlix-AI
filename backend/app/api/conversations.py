import logging
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException
from app.auth.dependencies import get_current_user
from app.models.schemas import ConversationResponse, MessageResponse, Citation
from app.database import get_supabase_client, memory_store

logger = logging.getLogger("knowlix.api.conversations")
router = APIRouter(prefix="/conversations", tags=["Conversations"])

@router.get("", response_model=List[ConversationResponse])
def get_user_conversations(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Retrieves all conversation sessions for the authenticated user.
    """
    user_id = current_user["id"]
    supabase = get_supabase_client()
    
    if supabase:
        try:
            res = supabase.table("conversations").select("*").eq("user_id", user_id).order("updated_at", desc=True).execute()
            if res and res.data:
                return res.data
        except Exception as e:
            logger.error(f"Failed to fetch conversations from Supabase: {e}")

    return []

@router.get("/{conversation_id}", response_model=ConversationResponse)
def get_conversation_details(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retrieves full chat message history and citations for a specific conversation.
    """
    user_id = current_user["id"]
    supabase = get_supabase_client()

    if supabase:
        try:
            conv_res = supabase.table("conversations").select("*").eq("id", conversation_id).eq("user_id", user_id).execute()
            if not conv_res or not conv_res.data:
                raise HTTPException(status_code=404, detail="Conversation not found or unauthorized.")

            conv_data = conv_res.data[0]
            msg_res = supabase.table("messages").select("*").eq("conversation_id", conversation_id).order("created_at", asc=True).execute()
            
            messages = []
            if msg_res and msg_res.data:
                for m in msg_res.data:
                    raw_cits = m.get("citations", []) or []
                    citations = [
                        Citation(
                            document_name=c.get("document_name", ""),
                            page_number=c.get("page_number", 1),
                            document_id=c.get("document_id", ""),
                            chunk_id=c.get("chunk_id", ""),
                            snippet=c.get("snippet", "")
                        )
                        for c in raw_cits
                    ]
                    messages.append(MessageResponse(
                        id=m["id"],
                        conversation_id=m["conversation_id"],
                        user_id=m["user_id"],
                        role=m["role"],
                        content=m["content"],
                        citations=citations,
                        created_at=m["created_at"]
                    ))

            conv_data["messages"] = messages
            return conv_data

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Failed to fetch conversation details from Supabase: {e}")
            raise HTTPException(status_code=500, detail="Error loading conversation details.")

    raise HTTPException(status_code=404, detail="Conversation not found.")

@router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Deletes conversation history and associated messages.
    """
    user_id = current_user["id"]
    supabase = get_supabase_client()

    if supabase:
        try:
            supabase.table("messages").delete().eq("conversation_id", conversation_id).eq("user_id", user_id).execute()
            supabase.table("conversations").delete().eq("id", conversation_id).eq("user_id", user_id).execute()
            return {"message": "Conversation successfully deleted.", "id": conversation_id}
        except Exception as e:
            logger.error(f"Failed to delete conversation: {e}")
            raise HTTPException(status_code=500, detail="Error deleting conversation.")

    return {"message": "Conversation deleted.", "id": conversation_id}
