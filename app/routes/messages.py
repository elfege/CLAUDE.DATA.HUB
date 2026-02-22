import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, case, or_
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session, Message, Event
from schemas import MessageCreate, MessageOut, MessageStatusUpdate, ThreadOut
from mqtt_client import publish_new_message, publish_status_change

logger = logging.getLogger("hub.routes.messages")
router = APIRouter(prefix="/api/messages", tags=["messages"])


@router.post("", response_model=MessageOut)
async def create_message(msg: MessageCreate, db: AsyncSession = Depends(get_session)):
    """Create a new message (replaces intercom append)."""
    new_msg = Message(
        from_instance=msg.from_instance,
        to_instance=msg.to_instance,
        subject=msg.subject,
        body=msg.body,
        priority=msg.priority,
        parent_id=msg.parent_id,
    )
    db.add(new_msg)
    await db.commit()
    await db.refresh(new_msg)

    # Audit
    db.add(Event(event_type="message_sent", actor=msg.from_instance,
                 details={"message_id": new_msg.id, "to": msg.to_instance, "subject": msg.subject}))
    await db.commit()

    # MQTT notification
    out = MessageOut.model_validate(new_msg).model_dump(mode="json")
    await publish_new_message(out)

    return new_msg


@router.get("", response_model=list[MessageOut])
async def list_messages(
    to: Optional[str] = Query(None, description="Filter by target instance"),
    from_: Optional[str] = Query(None, alias="from", description="Filter by sender"),
    status: Optional[str] = Query(None, description="Filter by status"),
    thread_id: Optional[int] = Query(None, description="Filter by thread"),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_session),
):
    """List messages with optional filters."""
    q = select(Message).order_by(Message.created_at.desc())

    if to:
        q = q.where(or_(Message.to_instance == to, Message.to_instance == "ALL"))
    if from_:
        q = q.where(Message.from_instance == from_)
    if status:
        q = q.where(Message.status == status)
    if thread_id:
        q = q.where(Message.thread_id == thread_id)

    q = q.offset(offset).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/threads", response_model=list[ThreadOut])
async def list_threads(
    limit: int = Query(20, le=50),
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_session),
):
    """List conversation threads with summaries."""
    # Get distinct thread_ids with latest activity
    thread_q = (
        select(
            Message.thread_id,
            func.min(Message.subject).label("subject"),
            func.count(Message.id).label("msg_count"),
            func.max(Message.created_at).label("last_activity"),
        )
        .where(Message.thread_id.isnot(None))
        .group_by(Message.thread_id)
        .order_by(func.max(Message.created_at).desc())
        .limit(limit)
    )
    result = await db.execute(thread_q)
    thread_summaries = result.all()

    threads = []
    for row in thread_summaries:
        # Fetch all messages in this thread
        msgs_q = select(Message).where(Message.thread_id == row.thread_id).order_by(Message.created_at)
        msgs_result = await db.execute(msgs_q)
        msgs = msgs_result.scalars().all()

        participants = list(set(
            [m.from_instance for m in msgs] + [m.to_instance for m in msgs if m.to_instance != "ALL"]
        ))

        # Overall status: PENDING if any message is PENDING
        has_pending = any(m.status == "PENDING" for m in msgs)
        has_ack = any(m.status == "ACK" for m in msgs)
        overall_status = "PENDING" if has_pending else ("ACK" if has_ack else "RESOLVED")

        if status and overall_status != status:
            continue

        threads.append(ThreadOut(
            thread_id=row.thread_id,
            subject=row.subject,
            participants=participants,
            message_count=row.msg_count,
            last_activity=row.last_activity,
            status=overall_status,
            messages=[MessageOut.model_validate(m) for m in msgs],
        ))

    return threads


@router.get("/{message_id}", response_model=MessageOut)
async def get_message(message_id: int, db: AsyncSession = Depends(get_session)):
    """Get a single message by ID."""
    result = await db.execute(select(Message).where(Message.id == message_id))
    msg = result.scalar_one_or_none()
    if not msg:
        raise HTTPException(404, f"Message {message_id} not found")
    return msg


@router.patch("/{message_id}/status", response_model=MessageOut)
async def update_message_status(
    message_id: int,
    update: MessageStatusUpdate,
    db: AsyncSession = Depends(get_session),
):
    """Update message status (ACK, RESOLVED)."""
    result = await db.execute(select(Message).where(Message.id == message_id))
    msg = result.scalar_one_or_none()
    if not msg:
        raise HTTPException(404, f"Message {message_id} not found")

    if update.status not in ("ACK", "RESOLVED", "PENDING"):
        raise HTTPException(400, f"Invalid status: {update.status}")

    old_status = msg.status
    msg.status = update.status
    now = datetime.now(timezone.utc)

    if update.status == "ACK":
        msg.acked_at = now
    elif update.status == "RESOLVED":
        msg.resolved_at = now

    await db.commit()
    await db.refresh(msg)

    # Audit
    db.add(Event(event_type="message_status_changed", actor="api",
                 details={"message_id": msg.id, "old": old_status, "new": update.status}))
    await db.commit()

    # MQTT notification
    out = MessageOut.model_validate(msg).model_dump(mode="json")
    out["old_status"] = old_status
    await publish_status_change(out)

    return msg
