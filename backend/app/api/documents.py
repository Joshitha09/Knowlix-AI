import logging
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from app.auth.dependencies import get_current_user
from app.models.schemas import DocumentResponse, DocumentStatusResponse
from app.services.document_service import DocumentService

logger = logging.getLogger("knowlix.api.documents")
router = APIRouter(prefix="/documents", tags=["Documents"])

@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Upload and process document (PDF, DOCX, TXT) for the authenticated user.
    """
    if not file or not file.filename:
        raise HTTPException(status_code=400, detail="No file provided.")

    user_id = current_user["id"]
    contents = await file.read()
    file_size = len(contents)

    try:
        doc = DocumentService.upload_and_process_document(
            file_bytes=contents,
            filename=file.filename,
            file_size=file_size,
            user_id=user_id
        )
        return doc
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Unexpected document upload error: {e}")
        raise HTTPException(status_code=500, detail="Failed to process document upload.")

@router.get("", response_model=List[DocumentResponse])
def get_user_documents(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Returns list of uploaded documents belonging to authenticated user.
    """
    return DocumentService.get_user_documents(current_user["id"])

@router.get("/{document_id}", response_model=DocumentResponse)
def get_document_details(
    document_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Fetch single document metadata by ID for authenticated user.
    """
    doc = DocumentService.get_document_by_id(document_id, current_user["id"])
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found or unauthorized.")
    return doc

@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
def get_document_status(
    document_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get processing status of a document for progress tracking in UI.
    """
    doc = DocumentService.get_document_by_id(document_id, current_user["id"])
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found or unauthorized.")

    status_str = doc.get("status", "UPLOADING")
    
    # Progress step mapping
    steps = {
        "Uploaded": True,
        "Text extracted": status_str in ("PROCESSING", "EMBEDDING", "INDEXING", "COMPLETED"),
        "Text chunked": status_str in ("EMBEDDING", "INDEXING", "COMPLETED"),
        "Embeddings generated": status_str in ("INDEXING", "COMPLETED"),
        "Added to vector database": status_str == "COMPLETED"
    }

    return DocumentStatusResponse(
        id=doc["id"],
        filename=doc["filename"],
        status=status_str,
        error_message=doc.get("error_message"),
        chunk_count=doc.get("chunk_count", 0),
        updated_at=doc.get("updated_at", ""),
        steps=steps
    )

@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Deletes document, database record, and ChromaDB vector embeddings.
    """
    user_id = current_user["id"]
    doc = DocumentService.get_document_by_id(document_id, user_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found or unauthorized.")

    success = DocumentService.delete_document(document_id, user_id)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to delete document.")

    return {"message": "Document and associated vector data successfully deleted.", "id": document_id}
