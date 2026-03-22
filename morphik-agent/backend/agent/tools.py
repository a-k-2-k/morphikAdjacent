"""
All agent tools.
Each tool is a callable that receives (db, user_id, **kwargs) and returns a string result.
Tool definitions (JSON Schema) are also exported here for function-calling.
"""
import asyncio
import json
import sys
import io
import textwrap
import uuid
from typing import Optional, Any

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Document, Chunk, GraphTriple
from agent.memory import save_memory, retrieve_memory
from graph.service import query_graph
from ingestion.embeddings import embed_text
from config import get_settings

settings = get_settings()


# ---------------------------------------------------------------- search ----

async def search_chunks(
    db: AsyncSession,
    user_id: str,
    query: str,
    k: int = 6,
    folder_name: Optional[str] = None,
    doc_id: Optional[str] = None,
) -> str:
    """Semantic vector search over all ingested chunks."""
    embedding = await embed_text(query)

    # Build base query
    stmt = (
        select(
            Chunk.id,
            Chunk.content,
            Chunk.is_image,
            Chunk.chunk_metadata,
            Chunk.document_id,
            Document.filename,
            Document.folder_id,
            (1 - Chunk.embedding.cosine_distance(embedding)).label("score"),
        )
        .join(Document, Document.id == Chunk.document_id)
        .where(Document.user_id == uuid.UUID(user_id))
        .where(Document.status == "completed")
    )

    if doc_id:
        stmt = stmt.where(Document.id == uuid.UUID(doc_id))

    stmt = stmt.order_by(
        Chunk.embedding.cosine_distance(embedding)
    ).limit(k)

    result = await db.execute(stmt)
    rows = result.all()

    if not rows:
        return "No relevant chunks found."

    parts = []
    for row in rows:
        parts.append(
            f"[Document: {row.filename} | Score: {row.score:.3f}]\n{row.content}"
        )
    return "\n\n---\n\n".join(parts)


# ------------------------------------------------------------- list docs ----

async def list_documents(
    db: AsyncSession,
    user_id: str,
    folder_name: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 20,
) -> str:
    """List ingested documents with metadata."""
    stmt = (
        select(Document)
        .where(Document.user_id == uuid.UUID(user_id))
    )
    if status:
        stmt = stmt.where(Document.status == status)
    stmt = stmt.order_by(Document.created_at.desc()).limit(limit)

    result = await db.execute(stmt)
    docs = result.scalars().all()

    if not docs:
        return "No documents found."

    lines = []
    for d in docs:
        lines.append(
            f"- id={d.id} | {d.filename} | status={d.status} | chunks={d.chunk_count} | created={d.created_at.date()}"
        )
    return "\n".join(lines)


# -------------------------------------------------------------- get doc -----

async def get_document(
    db: AsyncSession,
    user_id: str,
    doc_id: str,
    max_chunks: int = 10,
) -> str:
    """Retrieve the full content of a document by ID."""
    stmt = (
        select(Document)
        .where(Document.id == uuid.UUID(doc_id))
        .where(Document.user_id == uuid.UUID(user_id))
    )
    result = await db.execute(stmt)
    doc = result.scalar_one_or_none()

    if not doc:
        return f"Document {doc_id} not found."

    chunk_stmt = (
        select(Chunk)
        .where(Chunk.document_id == uuid.UUID(doc_id))
        .order_by(Chunk.chunk_index)
        .limit(max_chunks)
    )
    result = await db.execute(chunk_stmt)
    chunks = result.scalars().all()

    content = "\n\n".join(c.content for c in chunks)
    return f"Document: {doc.filename}\n\n{content}"


# ---------------------------------------------------------- execute code ----

async def execute_code(
    db: AsyncSession,
    user_id: str,
    code: str,
    timeout: int = 10,
) -> str:
    """Execute Python code in a restricted sandbox and return stdout."""
    try:
        from RestrictedPython import compile_restricted, safe_globals, limited_builtins

        byte_code = compile_restricted(code, "<agent_code>", "exec")
        output_buf = io.StringIO()

        glb = {
            **safe_globals,
            "__builtins__": {**limited_builtins, "print": lambda *a, **k: output_buf.write(" ".join(str(x) for x in a) + "\n")},
        }
        loc: dict[str, Any] = {}

        def _run():
            exec(byte_code, glb, loc)

        await asyncio.wait_for(asyncio.to_thread(_run), timeout=timeout)
        output = output_buf.getvalue()
        return output if output else "(no output)"

    except asyncio.TimeoutError:
        return "Error: Code execution timed out."
    except Exception as e:
        return f"Error: {e}"


# ----------------------------------------------------------- graph query ----

async def tool_query_graph(
    db: AsyncSession,
    user_id: str,
    entity: str,
    relationship_type: Optional[str] = None,
) -> str:
    """Traverse the knowledge graph for an entity."""
    triples = await query_graph(db, user_id, entity=entity, predicate=relationship_type)
    if not triples:
        return f"No graph relationships found for '{entity}'."

    lines = [f"- {t['subject']} --[{t['predicate']}]--> {t['object']}" for t in triples]
    return "\n".join(lines)


# ---------------------------------------------------------------- memory ----

async def tool_save_memory(
    db: AsyncSession,
    user_id: str,
    key: str,
    value: str,
) -> str:
    await save_memory(db, user_id, key, value)
    return f"Saved memory: {key}"


async def tool_retrieve_memory(
    db: AsyncSession,
    user_id: str,
    key: str,
) -> str:
    val = await retrieve_memory(db, user_id, key)
    if val is None:
        return f"No memory found for key: {key}"
    return f"{key}: {val}"


# ------------------------------------------------ tool definitions (JSON) ---

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_chunks",
            "description": "Semantic vector search over all ingested documents. Returns the most relevant text/image chunks for a query.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query"},
                    "k": {"type": "integer", "description": "Number of results to return (default 6)", "default": 6},
                    "folder_name": {"type": "string", "description": "Optional folder to restrict search"},
                    "doc_id": {"type": "string", "description": "Optional specific document ID to search within"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_documents",
            "description": "List all available documents with their metadata, status, and chunk count.",
            "parameters": {
                "type": "object",
                "properties": {
                    "folder_name": {"type": "string", "description": "Filter by folder name"},
                    "status": {"type": "string", "description": "Filter by status: processing, completed, failed"},
                    "limit": {"type": "integer", "description": "Max documents to return", "default": 20},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_document",
            "description": "Retrieve the full text content of a specific document by its ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "doc_id": {"type": "string", "description": "The document ID (UUID)"},
                    "max_chunks": {"type": "integer", "description": "Maximum chunks to retrieve", "default": 10},
                },
                "required": ["doc_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "execute_code",
            "description": "Execute Python code in a sandboxed environment for data analysis or computation. Returns stdout.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Python code to execute"},
                },
                "required": ["code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_graph",
            "description": "Query the knowledge graph for relationships involving a specific entity.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity": {"type": "string", "description": "The entity to look up (subject or object)"},
                    "relationship_type": {"type": "string", "description": "Optional predicate/relationship to filter by"},
                },
                "required": ["entity"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_memory",
            "description": "Persist an insight or piece of information for future agent sessions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "Memory key"},
                    "value": {"type": "string", "description": "Value to store"},
                },
                "required": ["key", "value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "retrieve_memory",
            "description": "Recall a previously saved insight by key.",
            "parameters": {
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "Memory key to retrieve"},
                },
                "required": ["key"],
            },
        },
    },
]


# -------------------------------------------------- dispatch table ----------

TOOL_HANDLERS = {
    "search_chunks": search_chunks,
    "list_documents": list_documents,
    "get_document": get_document,
    "execute_code": execute_code,
    "query_graph": tool_query_graph,
    "save_memory": tool_save_memory,
    "retrieve_memory": tool_retrieve_memory,
}
