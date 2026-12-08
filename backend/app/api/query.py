import uuid
import logging
from typing import Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from app.auth.dependencies import get_current_user
from app.models.schemas import QueryRequest, QueryResponse, Citation
from app.agents.workflow import run_rag_pipeline
from app.database import get_supabase_client, memory_store

logger = logging.getLogger("knowlix.api.query")
router = APIRouter(prefix="/query", tags=["Query & RAG"])

@router.post("", response_model=QueryResponse)
def execute_query(
    req: QueryRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Executes 7-agent LangGraph multi-agent retrieval pipeline for authenticated user query.
    Persists query, answer, and citations into database.
    """
    query_text = req.query.strip()
    if not query_text:
        raise HTTPException(status_code=400, detail="Query string cannot be empty.")

    user_id = current_user["id"]
    conv_id = req.conversation_id or str(uuid.uuid4())
    now_iso = datetime.utcnow().isoformat() + "Z"

    # Run LangGraph pipeline
    try:
        final_state = run_rag_pipeline(
            query=query_text,
            user_id=user_id,
            conversation_id=conv_id
        )
    except Exception as e:
        logger.error(f"LangGraph multi-agent execution failed: {e}")
        raise HTTPException(status_code=500, detail="Error executing multi-agent RAG workflow.")

    answer = final_state.get("final_answer", "No answer generated.")
    raw_citations = final_state.get("citations", [])
    agent_steps = final_state.get("agent_steps", [])

    citations = [
        Citation(
            document_name=c.get("document_name", "Document"),
            page_number=c.get("page_number", 1),
            document_id=c.get("document_id", ""),
            chunk_id=c.get("chunk_id", ""),
            snippet=c.get("snippet", "")
        )
        for c in raw_citations
    ]

    # Persist conversation & messages to database
    supabase = get_supabase_client()
    msg_id = str(uuid.uuid4())

    if supabase:
        try:
            # Check or create conversation
            conv_res = supabase.table("conversations").select("id").eq("id", conv_id).execute()
            if not conv_res or not conv_res.data:
                title = query_text[:40] + ("..." if len(query_text) > 40 else "")
                supabase.table("conversations").insert({
                    "id": conv_id,
                    "user_id": user_id,
                    "title": title,
                    "created_at": now_iso,
                    "updated_at": now_iso
                }).execute()

            # Insert user message
            supabase.table("messages").insert({
                "id": str(uuid.uuid4()),
                "conversation_id": conv_id,
                "user_id": user_id,
                "role": "user",
                "content": query_text,
                "created_at": now_iso
            }).execute()

            # Insert assistant message
            citation_dicts = [c.dict() for c in citations]
            supabase.table("messages").insert({
                "id": msg_id,
                "conversation_id": conv_id,
                "user_id": user_id,
                "role": "assistant",
                "content": answer,
                "citations": citation_dicts,
                "created_at": now_iso
            }).execute()

        except Exception as db_err:
            logger.error(f"Failed to persist conversation history to Supabase: {db_err}")

    return QueryResponse(
        query=query_text,
        answer=answer,
        citations=citations,
        conversation_id=conv_id,
        message_id=msg_id,
        agent_steps=agent_steps
    )
