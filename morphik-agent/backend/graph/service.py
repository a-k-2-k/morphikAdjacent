"""
Knowledge graph extraction and query service.
Extracts (subject, predicate, object) triples from document text using an LLM,
then stores them in Postgres for traversal queries.
"""
import asyncio
import json
import uuid
from typing import Optional

import litellm
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import GraphTriple
from config import get_settings

logger = structlog.get_logger()
settings = get_settings()

EXTRACTION_PROMPT = """\
Extract knowledge graph triples from the following text.
Return a JSON array of objects with keys: "subject", "predicate", "object".
Focus on factual relationships, named entities, and key concepts.
Limit to the 20 most important triples. Return only valid JSON, no other text.

Text:
{text}
"""


async def extract_triples(text: str) -> list[dict]:
    """Call LLM to extract (subject, predicate, object) triples."""
    try:
        response = await asyncio.to_thread(
            litellm.completion,
            model=settings.llm_model,
            messages=[{
                "role": "user",
                "content": EXTRACTION_PROMPT.format(text=text[:4000]),
            }],
            max_tokens=1024,
            response_format={"type": "json_object"},
        )
        raw = response.choices[0].message.content
        data = json.loads(raw)
        # Handle both {"triples": [...]} and [...]
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("triples", "results", "entities"):
                if key in data and isinstance(data[key], list):
                    return data[key]
    except Exception as e:
        logger.warning("triple_extraction_failed", error=str(e))
    return []


async def extract_and_store_triples(
    db: AsyncSession,
    doc_id: str,
    user_id: str,
    text: str,
) -> int:
    triples = await extract_triples(text)
    count = 0
    for t in triples:
        subj = t.get("subject", "").strip()
        pred = t.get("predicate", "").strip()
        obj = t.get("object", "").strip()
        if subj and pred and obj:
            db.add(GraphTriple(
                id=uuid.uuid4(),
                document_id=uuid.UUID(doc_id),
                user_id=uuid.UUID(user_id),
                subject=subj,
                predicate=pred,
                object=obj,
            ))
            count += 1
    await db.flush()
    return count


async def query_graph(
    db: AsyncSession,
    user_id: str,
    entity: Optional[str] = None,
    predicate: Optional[str] = None,
    limit: int = 50,
) -> list[dict]:
    """Query the graph for triples matching entity (subject or object) and optional predicate."""
    stmt = select(GraphTriple).where(GraphTriple.user_id == uuid.UUID(user_id))

    if entity:
        from sqlalchemy import or_, func
        stmt = stmt.where(
            or_(
                func.lower(GraphTriple.subject).contains(entity.lower()),
                func.lower(GraphTriple.object).contains(entity.lower()),
            )
        )
    if predicate:
        stmt = stmt.where(
            GraphTriple.predicate.ilike(f"%{predicate}%")
        )

    stmt = stmt.limit(limit)
    result = await db.execute(stmt)
    rows = result.scalars().all()

    return [
        {
            "id": str(t.id),
            "subject": t.subject,
            "predicate": t.predicate,
            "object": t.object,
            "document_id": str(t.document_id),
        }
        for t in rows
    ]


async def get_all_triples(db: AsyncSession, user_id: str) -> list[dict]:
    """Return all triples for the graph visualization."""
    stmt = select(GraphTriple).where(GraphTriple.user_id == uuid.UUID(user_id)).limit(500)
    result = await db.execute(stmt)
    rows = result.scalars().all()
    return [
        {
            "id": str(t.id),
            "subject": t.subject,
            "predicate": t.predicate,
            "object": t.object,
            "document_id": str(t.document_id),
        }
        for t in rows
    ]
