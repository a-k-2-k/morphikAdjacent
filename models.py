from pydantic import BaseModel, Field
from typing import Optional, Any
from enum import Enum


class DocumentStatus(str, Enum):
    processing = "processing"
    completed = "completed"
    failed = "failed"


class DocumentResponse(BaseModel):
    external_id: str
    filename: str
    status: DocumentStatus
    metadata: dict[str, Any] = {}
    chunk_count: int = 0
    error: Optional[str] = None


class ChunkResult(BaseModel):
    content: str
    score: float
    document_id: str
    chunk_index: int
    filename: str
    metadata: dict[str, Any] = {}
    is_image: bool = False
    image_url: Optional[str] = None  # base64 data URI for image chunks


class RetrieveRequest(BaseModel):
    query: str
    k: int = Field(default=4, ge=1, le=20)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    filters: Optional[dict[str, Any]] = None
    folder_name: Optional[str] = None
    use_colpali: bool = True  # use visual understanding for image chunks


class QueryRequest(BaseModel):
    query: str
    k: int = Field(default=4, ge=1, le=20)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    filters: Optional[dict[str, Any]] = None
    folder_name: Optional[str] = None
    stream: bool = True
    use_colpali: bool = True
    max_tokens: int = Field(default=4096, ge=1, le=16000)


class FolderCreate(BaseModel):
    name: str
    description: Optional[str] = None


class FolderResponse(BaseModel):
    name: str
    description: Optional[str] = None
    document_count: int = 0


class IngestTextRequest(BaseModel):
    content: str
    filename: str = "untitled.txt"
    metadata: Optional[dict[str, Any]] = None
    folder_name: Optional[str] = None


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "0.1.0"
