"""
ARQ background worker for document ingestion.
"""
import asyncio
import uuid

import structlog
from arq.connections import RedisSettings
from sqlalchemy import update

from config import get_settings
from db.database import AsyncSessionLocal
from db.models import Document, Chunk
from ingestion.parser import parse_file
from ingestion.embeddings import embed_text, embed_image
from graph.service import extract_and_store_triples

logger = structlog.get_logger()
settings = get_settings()


async def process_document(
    ctx: dict,
    doc_id: str,
    file_path: str,
    filename: str,
    user_id: str,
    pii_redact: bool = False,
) -> None:
    log = logger.bind(doc_id=doc_id, filename=filename)
    log.info("ingestion_started")

    async with AsyncSessionLocal() as db:
        try:
            with open(file_path, "rb") as f:
                data = f.read()

            chunks = parse_file(data, filename)
            log.info("parsed", chunk_count=len(chunks))

            db_chunks = []
            full_text_parts = []

            for idx, (content, meta) in enumerate(chunks):
                is_image = meta.get("is_image", False)
                image_b64 = meta.get("image_b64")
                image_media_type = meta.get("image_media_type", "image/png")

                if is_image and image_b64:
                    desc, embedding = await embed_image(image_b64, image_media_type)
                    full_text_parts.append(desc)
                    chunk_content = desc
                else:
                    embedding = await embed_text(content)
                    full_text_parts.append(content)
                    chunk_content = content

                chunk_meta = {k: v for k, v in meta.items()
                              if k not in ("image_b64", "is_image", "image_media_type")}

                db_chunks.append(Chunk(
                    id=uuid.uuid4(),
                    document_id=uuid.UUID(doc_id),
                    content=chunk_content,
                    chunk_index=idx,
                    embedding=embedding,
                    is_image=is_image,
                    image_data=image_b64 if is_image else None,
                    image_media_type=image_media_type if is_image else None,
                    chunk_metadata=chunk_meta,
                ))

            db.add_all(db_chunks)

            # Extract knowledge graph triples
            full_text = "\n".join(full_text_parts[:20])
            if full_text.strip():
                await extract_and_store_triples(db, doc_id, user_id, full_text)

            await db.execute(
                update(Document)
                .where(Document.id == uuid.UUID(doc_id))
                .values(status="completed", chunk_count=len(db_chunks), error=None)
            )
            await db.commit()
            log.info("ingestion_completed", chunks=len(db_chunks))

        except Exception as e:
            log.error("ingestion_failed", error=str(e))
            await db.rollback()
            await db.execute(
                update(Document)
                .where(Document.id == uuid.UUID(doc_id))
                .values(status="failed", error=str(e))
            )
            await db.commit()


class WorkerSettings:
    functions = [process_document]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 5
    job_timeout = 600
