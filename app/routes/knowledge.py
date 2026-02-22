import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session, Knowledge, Event
from schemas import KnowledgeCreate, KnowledgeOut
from mqtt_client import publish_knowledge_update

logger = logging.getLogger("hub.routes.knowledge")
router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


@router.post("", response_model=KnowledgeOut)
async def create_entry(entry: KnowledgeCreate, db: AsyncSession = Depends(get_session)):
    """Create a knowledge base entry."""
    new_entry = Knowledge(
        category=entry.category,
        title=entry.title,
        content=entry.content,
        tags=entry.tags,
        source_instance=entry.source_instance,
        project=entry.project,
    )
    db.add(new_entry)
    await db.commit()
    await db.refresh(new_entry)

    # Audit
    db.add(Event(event_type="knowledge_created", actor=entry.source_instance or "api",
                 details={"id": new_entry.id, "title": entry.title, "category": entry.category}))
    await db.commit()

    # MQTT
    out = KnowledgeOut.model_validate(new_entry).model_dump(mode="json")
    await publish_knowledge_update(out)

    return new_entry


@router.get("", response_model=list[KnowledgeOut])
async def list_entries(
    category: Optional[str] = Query(None),
    project: Optional[str] = Query(None),
    search: Optional[str] = Query(None, description="Search title and content"),
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_session),
):
    """List/search knowledge base entries."""
    q = select(Knowledge).order_by(Knowledge.updated_at.desc())

    if category:
        q = q.where(Knowledge.category == category)
    if project:
        q = q.where(Knowledge.project == project)
    if search:
        pattern = f"%{search}%"
        q = q.where(or_(Knowledge.title.ilike(pattern), Knowledge.content.ilike(pattern)))

    q = q.limit(limit)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{entry_id}", response_model=KnowledgeOut)
async def get_entry(entry_id: int, db: AsyncSession = Depends(get_session)):
    """Get a specific knowledge entry."""
    result = await db.execute(select(Knowledge).where(Knowledge.id == entry_id))
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(404, f"Knowledge entry {entry_id} not found")
    return entry


@router.put("/{entry_id}", response_model=KnowledgeOut)
async def update_entry(entry_id: int, update: KnowledgeCreate, db: AsyncSession = Depends(get_session)):
    """Update a knowledge entry."""
    result = await db.execute(select(Knowledge).where(Knowledge.id == entry_id))
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(404, f"Knowledge entry {entry_id} not found")

    entry.category = update.category
    entry.title = update.title
    entry.content = update.content
    entry.tags = update.tags
    entry.source_instance = update.source_instance
    entry.project = update.project

    await db.commit()
    await db.refresh(entry)

    # MQTT
    out = KnowledgeOut.model_validate(entry).model_dump(mode="json")
    await publish_knowledge_update(out)

    return entry


@router.delete("/{entry_id}")
async def delete_entry(entry_id: int, db: AsyncSession = Depends(get_session)):
    """Delete a knowledge entry."""
    result = await db.execute(select(Knowledge).where(Knowledge.id == entry_id))
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(404, f"Knowledge entry {entry_id} not found")
    await db.delete(entry)
    await db.commit()
    return {"status": "deleted", "id": entry_id}
