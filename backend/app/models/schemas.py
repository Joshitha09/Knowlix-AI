from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field
from datetime import datetime

class UserProfile(BaseModel):
    id: str
    email: str
    full_name: Optional[str] = None
    created_at: Optional[str] = None

class DocumentResponse(BaseModel):
    id: str
    user_id: str
    filename: str
    file_type: str
    file_size: int
    storage_path: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    chunk_count: int = 0
    created_at: str
    updated_at: str

class DocumentStatusResponse(BaseModel):
    id: str
    filename: str
    status: str
    error_message: Optional[str] = None
    chunk_count: int = 0
    updated_at: str
    steps: Dict[str, bool] = Field(default_factory=dict)

class DocumentChunkSchema(BaseModel):
    id: str
    document_id: str
    user_id: str
    chunk_index: int
    page_number: int = 1
    content: str

class Citation(BaseModel):
    document_name: str
    page_number: int
    document_id: str
    chunk_id: Optional[str] = None
    snippet: Optional[str] = None

class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Natural language user query")
    conversation_id: Optional[str] = Field(None, description="Optional existing conversation ID")

class QueryResponse(BaseModel):
    query: str
    answer: str
    citations: List[Citation] = Field(default_factory=list)
    conversation_id: str
    message_id: Optional[str] = None
    agent_steps: List[str] = Field(default_factory=list)

class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    user_id: str
    role: str
    content: str
    citations: List[Citation] = Field(default_factory=list)
    created_at: str

class ConversationResponse(BaseModel):
    id: str
    user_id: str
    title: str
    created_at: str
    updated_at: str
    messages: Optional[List[MessageResponse]] = None

class SummarizeRequest(BaseModel):
    document_id: str = Field(..., description="ID of the already-uploaded document to summarize")
    mode: str = Field("concise", description="Summary mode: 'concise' or 'detailed'")

class SummarizeResponse(BaseModel):
    document_id: str
    filename: str
    mode: str
    summary: str
    key_points: List[str] = Field(default_factory=list)
    agent_steps: List[str] = Field(default_factory=list)
    chunk_count: int = 0

class HealthResponse(BaseModel):
    status: str
    supabase_connected: bool
    chromadb_available: bool
    ai_configured: bool
    timestamp: str

class ErrorResponse(BaseModel):
    detail: str
    error_code: Optional[str] = None
