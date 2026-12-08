import logging
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException
from app.auth.dependencies import get_current_user
from app.models.schemas import SummarizeRequest, SummarizeResponse
from app.services.document_service import DocumentService
from app.agents.nodes import run_summarization

logger = logging.getLogger("knowlix.api.summarize")
router = APIRouter(prefix="/summarize", tags=["Summarization"])


@router.post("", response_model=SummarizeResponse)
def summarize_document(
    req: SummarizeRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Generates a concise or detailed AI summary of a previously uploaded document.
    Retrieves all indexed chunks for the document and synthesizes them using
    the Groq LLM (with deterministic fallback when Groq is unavailable).
    """
    user_id = current_user["id"]

    # Validate mode
    mode = req.mode.lower().strip()
    if mode not in ("concise", "detailed"):
        raise HTTPException(
            status_code=400,
            detail="Invalid mode. Use 'concise' or 'detailed'.",
        )

    # Verify the document exists and belongs to this user
    doc = DocumentService.get_document_by_id(req.document_id, user_id)
    if not doc:
        raise HTTPException(
            status_code=404,
            detail="Document not found or you do not have permission to access it.",
        )

    # Only summarize fully-processed documents
    if doc.get("status") not in ("COMPLETED",):
        raise HTTPException(
            status_code=400,
            detail=f"Document is not ready for summarization (status: {doc.get('status')}). "
                   "Please wait for processing to complete.",
        )

    filename = doc.get("filename", "Document")
    logger.info(
        f"Summarization requested: doc={req.document_id}, "
        f"user={user_id[:8]}…, mode={mode}"
    )

    try:
        result = run_summarization(
            document_id=req.document_id,
            user_id=user_id,
            filename=filename,
            mode=mode,
        )
    except Exception as e:
        logger.error(f"Summarization failed for doc {req.document_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="An error occurred while generating the document summary.",
        )

    return SummarizeResponse(
        document_id=req.document_id,
        filename=filename,
        mode=mode,
        summary=result["summary"],
        key_points=result.get("key_points", []),
        agent_steps=result.get("agent_steps", []),
        chunk_count=result.get("chunk_count", 0),
    )
