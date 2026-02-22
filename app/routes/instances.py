import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session, Instance, Event
from schemas import InstanceHeartbeat, InstanceOut
from mqtt_client import publish_instance_heartbeat

logger = logging.getLogger("hub.routes.instances")
router = APIRouter(prefix="/api/instances", tags=["instances"])


@router.get("", response_model=list[InstanceOut])
async def list_instances(
    status: str = Query(None, description="Filter by online/offline"),
    db: AsyncSession = Depends(get_session),
):
    """List all registered instances."""
    q = select(Instance).order_by(Instance.instance_id)
    if status:
        q = q.where(Instance.status == status)
    result = await db.execute(q)
    return result.scalars().all()


@router.post("/heartbeat", response_model=InstanceOut)
async def heartbeat(hb: InstanceHeartbeat, db: AsyncSession = Depends(get_session)):
    """Register or update instance heartbeat. Creates instance if not exists."""
    result = await db.execute(select(Instance).where(Instance.instance_id == hb.instance_id))
    instance = result.scalar_one_or_none()

    now = datetime.now(timezone.utc)

    if instance:
        instance.last_heartbeat = now
        instance.status = "online"
        if hb.machine:
            instance.machine = hb.machine
        if hb.ip:
            instance.ip = hb.ip
        if hb.claude_md_path:
            instance.claude_md_path = hb.claude_md_path
        if hb.typical_projects:
            instance.typical_projects = hb.typical_projects
        if hb.metadata:
            instance.metadata_ = hb.metadata
        instance.updated_at = now
    else:
        instance = Instance(
            instance_id=hb.instance_id,
            machine=hb.machine,
            ip=hb.ip,
            claude_md_path=hb.claude_md_path,
            typical_projects=hb.typical_projects,
            last_heartbeat=now,
            status="online",
            metadata_=hb.metadata or {},
        )
        db.add(instance)

    await db.commit()
    await db.refresh(instance)

    # MQTT
    await publish_instance_heartbeat(hb.instance_id, "online")

    return instance


@router.get("/{instance_id}", response_model=InstanceOut)
async def get_instance(instance_id: str, db: AsyncSession = Depends(get_session)):
    """Get a specific instance by ID."""
    result = await db.execute(select(Instance).where(Instance.instance_id == instance_id))
    instance = result.scalar_one_or_none()
    if not instance:
        raise HTTPException(404, f"Instance '{instance_id}' not found")
    return instance


@router.delete("/{instance_id}")
async def delete_instance(instance_id: str, db: AsyncSession = Depends(get_session)):
    """Remove an instance from the registry."""
    result = await db.execute(select(Instance).where(Instance.instance_id == instance_id))
    instance = result.scalar_one_or_none()
    if not instance:
        raise HTTPException(404, f"Instance '{instance_id}' not found")
    await db.delete(instance)
    await db.commit()
    return {"status": "deleted", "instance_id": instance_id}
