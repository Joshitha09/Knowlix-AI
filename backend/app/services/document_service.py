import os
import uuid
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from app.config import settings
from app.database import get_supabase_client, memory_store
from app.document_processing.extractor import extract_text_from_file
from app.document_processing.chunker import chunk_document
from app.vectorstore.chromadb_client import chroma_manager

logger = logging.getLogger("knowlix.document_service")

ALLOWED_EXTENSIONS = {"pdf", "docx", "doc", "txt", "md", "csv", "xlsx", "xls"}

def validate_file(filename: str, file_size: int):
    ext = filename.split(".")[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '.{ext}'. "
            f"Supported: PDF, DOCX, TXT, CSV, XLSX, XLS."
        )
    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if file_size > max_bytes:
        raise ValueError(f"File size exceeds maximum allowed limit of {settings.MAX_FILE_SIZE_MB}MB.")

class DocumentService:
    @staticmethod
    def upload_and_process_document(
        file_bytes: bytes,
        filename: str,
        file_size: int,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Executes real document upload & pipeline processing:
        UPLOADING -> PROCESSING -> EMBEDDING -> INDEXING -> COMPLETED
        """
        validate_file(filename, file_size)

        document_id = str(uuid.uuid4())
        ext = filename.split(".")[-1].lower() if "." in filename else "txt"
        
        # Local upload storage directory
        temp_dir = os.path.join(settings.CHROMA_PERSIST_DIRECTORY, "..", "uploads", user_id)
        os.makedirs(temp_dir, exist_ok=True)
        local_file_path = os.path.join(temp_dir, f"{document_id}_{filename}")

        with open(local_file_path, "wb") as f:
            f.write(file_bytes)

        now_iso = datetime.utcnow().isoformat() + "Z"
        doc_record = {
            "id": document_id,
            "user_id": user_id,
            "filename": filename,
            "file_type": ext.upper(),
            "file_size": file_size,
            "storage_path": local_file_path,
            "status": "UPLOADING",
            "error_message": None,
            "chunk_count": 0,
            "created_at": now_iso,
            "updated_at": now_iso
        }

        # Save to database
        supabase = get_supabase_client()
        if supabase:
            try:
                supabase.table("documents").insert(doc_record).execute()
            except Exception as e:
                logger.error(f"Supabase insert failed for doc {document_id}: {e}")
                memory_store.documents[document_id] = doc_record
        else:
            memory_store.documents[document_id] = doc_record

        # Process document through processing pipeline
        try:
            # 1. PROCESSING: Text extraction
            DocumentService._update_status(document_id, "PROCESSING", supabase)
            pages = extract_text_from_file(local_file_path, ext)

            # 2. EMBEDDING & CHUNKING
            DocumentService._update_status(document_id, "EMBEDDING", supabase)
            chunks = chunk_document(
                pages=pages,
                document_id=document_id,
                user_id=user_id,
                document_name=filename
            )

            # 3. INDEXING into ChromaDB
            DocumentService._update_status(document_id, "INDEXING", supabase)
            chroma_manager.add_chunks(chunks)

            # Save chunks metadata to Supabase document_chunks table if available
            if supabase and chunks:
                try:
                    chunk_rows = [
                        {
                            "id": str(uuid.uuid4()),
                            "document_id": document_id,
                            "user_id": user_id,
                            "chunk_index": c.chunk_index,
                            "page_number": c.page_number,
                            "content": c.content,
                            "created_at": now_iso
                        }
                        for c in chunks
                    ]
                    supabase.table("document_chunks").insert(chunk_rows).execute()
                except Exception as db_err:
                    logger.warning(f"Failed to persist chunk rows in Supabase DB: {db_err}")

            # 4. COMPLETED
            doc_record["chunk_count"] = len(chunks)
            DocumentService._update_status(document_id, "COMPLETED", supabase, chunk_count=len(chunks))
            doc_record["status"] = "COMPLETED"
            return doc_record

        except Exception as err:
            logger.error(f"Pipeline processing failed for document '{filename}': {err}")
            err_msg = str(err)
            DocumentService._update_status(document_id, "FAILED", supabase, error_message=err_msg)
            doc_record["status"] = "FAILED"
            doc_record["error_message"] = err_msg
            return doc_record

    @staticmethod
    def _update_status(
        document_id: str,
        status: str,
        supabase=None,
        error_message: str = None,
        chunk_count: int = None
    ):
        now_iso = datetime.utcnow().isoformat() + "Z"
        updates = {"status": status, "updated_at": now_iso}
        if error_message:
            updates["error_message"] = error_message
        if chunk_count is not None:
            updates["chunk_count"] = chunk_count

        if supabase:
            try:
                supabase.table("documents").update(updates).eq("id", document_id).execute()
            except Exception as e:
                logger.error(f"Failed to update document status in Supabase: {e}")

        if document_id in memory_store.documents:
            memory_store.documents[document_id].update(updates)

    @staticmethod
    def get_user_documents(user_id: str) -> List[Dict[str, Any]]:
        supabase = get_supabase_client()
        if supabase:
            try:
                res = supabase.table("documents").select("*").eq("user_id", user_id).order("created_at", desc=True).execute()
                if res and res.data:
                    return res.data
            except Exception as e:
                logger.error(f"Failed to fetch documents from Supabase: {e}")

        # Fallback memory store
        return [doc for doc in memory_store.documents.values() if doc.get("user_id") == user_id]

    @staticmethod
    def get_document_by_id(document_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        supabase = get_supabase_client()
        if supabase:
            try:
                res = supabase.table("documents").select("*").eq("id", document_id).eq("user_id", user_id).execute()
                if res and res.data and len(res.data) > 0:
                    return res.data[0]
            except Exception as e:
                logger.error(f"Failed to fetch document by id from Supabase: {e}")

        doc = memory_store.documents.get(document_id)
        if doc and doc.get("user_id") == user_id:
            return doc
        return None

    @staticmethod
    def delete_document(document_id: str, user_id: str) -> bool:
        """
        Deletes document from database, ChromaDB vector store, and filesystem storage.
        No orphaned vectors left.
        """
        # 1. Delete ChromaDB vectors
        chroma_manager.delete_document_vectors(document_id, user_id)

        # 2. Delete DB record
        supabase = get_supabase_client()
        if supabase:
            try:
                # Delete chunks
                supabase.table("document_chunks").delete().eq("document_id", document_id).eq("user_id", user_id).execute()
                # Delete doc
                supabase.table("documents").delete().eq("id", document_id).eq("user_id", user_id).execute()
            except Exception as e:
                logger.error(f"Supabase delete failed for doc {document_id}: {e}")

        doc = memory_store.documents.get(document_id)
        if doc:
            storage_path = doc.get("storage_path")
            if storage_path and os.path.exists(storage_path):
                try:
                    os.remove(storage_path)
                except Exception as file_err:
                    logger.warning(f"Could not remove local file {storage_path}: {file_err}")
            memory_store.documents.pop(document_id, None)

        return True
