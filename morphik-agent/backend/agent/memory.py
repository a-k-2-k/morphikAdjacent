"""
Persistent key-value memory store for agent sessions (per-user, Postgres-backed).
"""
import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import AgentMemory


async def save_memory(db: AsyncSession, user_id: str, key: str, value: str) -> None:
    """Upsert a memory entry."""
    stmt = insert(AgentMemory).values(
        id=uuid.uuid4(),
        user_id=uuid.UUID(user_id),
        key=key,
        value=value,
    ).on_conflict_do_update(
        constraint="uq_memory_user_key",
        set_={"value": value},
    )
    await db.execute(stmt)
    await db.commit()


async def retrieve_memory(db: AsyncSession, user_id: str, key: str) -> Optional[str]:
    """Retrieve a memory entry by key."""
    stmt = select(AgentMemory).where(
        AgentMemory.user_id == uuid.UUID(user_id),
        AgentMemory.key == key,
    )
    result = await db.execute(stmt)
    row = result.scalar_one_or_none()
    return row.value if row else None


async def list_memories(db: AsyncSession, user_id: str) -> list[dict]:
    """List all memories for a user."""
    stmt = select(AgentMemory).where(AgentMemory.user_id == uuid.UUID(user_id))
    result = await db.execute(stmt)
    rows = result.scalars().all()
    return [{"key": r.key, "value": r.value, "updated_at": r.updated_at.isoformat()} for r in rows]
