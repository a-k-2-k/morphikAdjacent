"""
All API routes. Mounted in main.py.
"""
import os
import uuid
import shutil
from typing import Optional, Any

import structlog
from arq import create_pool
from arq.connections import RedisSettings
from fastapi import (
    APIRouter, Depends, File, Form, HTTPException, Query,
    UploadFile, status,
)
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from agent.loop import run_agent
from agent.memory import list_memories, retrieve_memory, save_memory
from api.auth import (
    create_access_token, get_current_user, hash_password,
    require_role, verify_password,
)
from config import get_settings
from db.database import get_session
from db.models import Document, Folder, User
from graph.service import get_all_triples, query_graph
from ingestion.embeddings import embed_text

logger = structlog.get_logger()
settings = get_settings()

router = APIRouter()


# ------------------------------------------------------------------ health --

@router.get("/health")
async def health():
    return {"status": "healthy", "version": "0.1.0"}


# ------------------------------------------------------------------- auth ---

class RegisterRequest(BaseModel):
    email: str
    password: str
    role: str = "writer"


@router.post("/auth/register", status_code=201)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_session)):
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(400, "Email already registered")
    user = User(
        id=uuid.uuid4(),
        email=body.email,
        hashed_password=hash_password(body.password),
        role=body.role,
    )
    db.add(user)
    await db.commit()
    return {"id": str(user.id), "email": user.email, "role": user.role}


@router.post("/auth/token")
async def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_session),
):
    result = await db.execute(select(User).where(User.email == form.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(form.password, user.hashed_password):
        raise HTTPException(401, "Invalid email or password")
    token = create_access_token(str(user.id), user.role)
    return {"access_token": token, "token_type": "bearer"}


# --------------------------------------------------------------- folders ---

@router.post("/folders", status_code=201)
async def create_folder(
    name: str,
    description: Optional[str] = None,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    folder = Folder(id=uuid.uuid4(), name=name, description=description, user_id=user.id)
    db.add(folder)
    await db.commit()
    return {"id": str(folder.id), "name": folder.name}


@router.get("/folders")
async def list_folders(
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    result = await db.execute(select(Folder).where(Folder.user_id == user.id))
    folders = result.scalars().all()
    return [{"id": str(f.id), "name": f.name, "description": f.description} for f in folders]


# --------------------------------------------------------------- ingest ----

@router.post("/ingest", status_code=202)
async def ingest_file(
    file: UploadFile = File(...),
    folder_name: Optional[str] = Form(None),
    metadata: Optional[str] = Form(None),
    pii_redact: bool = Form(False),
    db: AsyncSession = Depends(get_session),
    user: User = Depends(require_role("admin", "writer")),
):
    os.makedirs(settings.upload_dir, exist_ok=True)
    doc_id = uuid.uuid4()
    safe_name = os.path.basename(file.filename or "upload.bin")
    file_path = os.path.join(settings.upload_dir, f"{doc_id}_{safe_name}")

    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {settings.max_upload_mb} MB limit")

    with open(file_path, "wb") as f:
        f.write(content)

    doc_meta = {}
    if metadata:
        import json
        try:
            doc_meta = json.loads(metadata)
        except Exception:
            pass

    doc = Document(
        id=doc_id,
        filename=safe_name,
        content_type=file.content_type,
        status="processing",
        user_id=user.id,
        doc_metadata=doc_meta,
        file_path=file_path,
    )
    db.add(doc)
    await db.commit()

    # Queue background job
    pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    await pool.enqueue_job(
        "process_document",
        str(doc_id),
        file_path,
        safe_name,
        str(user.id),
        pii_redact,
    )
    await pool.close()

    return {"external_id": str(doc_id), "filename": safe_name, "status": "processing"}


# ------------------------------------------------------------- documents ---

@router.get("/documents")
async def list_documents(
    folder_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    skip: int = Query(0),
    limit: int = Query(50),
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    stmt = select(Document).where(Document.user_id == user.id)
    if folder_id:
        stmt = stmt.where(Document.folder_id == uuid.UUID(folder_id))
    if status:
        stmt = stmt.where(Document.status == status)
    stmt = stmt.order_by(Document.created_at.desc()).offset(skip).limit(limit)

    result = await db.execute(stmt)
    docs = result.scalars().all()
    return [
        {
            "id": str(d.id),
            "filename": d.filename,
            "status": d.status,
            "chunk_count": d.chunk_count,
            "metadata": d.doc_metadata,
            "created_at": d.created_at.isoformat(),
            "error": d.error,
        }
        for d in docs
    ]


@router.get("/documents/{doc_id}")
async def get_document(
    doc_id: str,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document)
        .where(Document.id == uuid.UUID(doc_id))
        .where(Document.user_id == user.id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(404, "Document not found")
    return {
        "id": str(doc.id),
        "filename": doc.filename,
        "status": doc.status,
        "chunk_count": doc.chunk_count,
        "metadata": doc.doc_metadata,
        "created_at": doc.created_at.isoformat(),
        "error": doc.error,
    }


@router.delete("/documents/{doc_id}", status_code=204)
async def delete_document(
    doc_id: str,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(require_role("admin", "writer")),
):
    result = await db.execute(
        select(Document)
        .where(Document.id == uuid.UUID(doc_id))
        .where(Document.user_id == user.id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(404, "Document not found")

    if doc.file_path and os.path.exists(doc.file_path):
        os.remove(doc.file_path)

    await db.execute(delete(Document).where(Document.id == uuid.UUID(doc_id)))
    await db.commit()


# ---------------------------------------------------------------- search ---

class SearchResult(BaseModel):
    content: str
    score: float
    document_id: str
    filename: str
    chunk_index: int
    is_image: bool
    metadata: dict


@router.get("/search")
async def search(
    query: str = Query(...),
    k: int = Query(6),
    folder_name: Optional[str] = Query(None),
    doc_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    from agent.tools import search_chunks as _search
    result = await _search(db, str(user.id), query, k=k, folder_name=folder_name, doc_id=doc_id)
    return {"query": query, "results": result}


# ----------------------------------------------------------------- query ---

class QueryRequest(BaseModel):
    query: str
    system_context: Optional[str] = None


@router.post("/query")
async def query_agent(
    body: QueryRequest,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    """
    Agentic query endpoint. Returns SSE stream.
    Client should parse each 'data: {...}' line.
    Final event has type='final' with { response, tool_history, content_blocks }.
    """
    async def event_stream():
        async for chunk in run_agent(db, str(user.id), body.query, body.system_context):
            yield chunk

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# -------------------------------------------------------------- graph ------

@router.get("/graph/query")
async def graph_query(
    entity: str = Query(...),
    relationship_type: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    triples = await query_graph(db, str(user.id), entity=entity, predicate=relationship_type)
    return {"entity": entity, "triples": triples}


@router.get("/graph/all")
async def graph_all(
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    triples = await get_all_triples(db, str(user.id))
    return {"triples": triples}


# --------------------------------------------------------------- memory ----

class MemoryRequest(BaseModel):
    key: str
    value: str


@router.post("/memory/save")
async def memory_save(
    body: MemoryRequest,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    await save_memory(db, str(user.id), body.key, body.value)
    return {"status": "saved", "key": body.key}


@router.get("/memory/retrieve")
async def memory_retrieve(
    key: str = Query(...),
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    val = await retrieve_memory(db, str(user.id), key)
    return {"key": key, "value": val}


@router.get("/memory/list")
async def memory_list(
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    memories = await list_memories(db, str(user.id))
    return {"memories": memories}
