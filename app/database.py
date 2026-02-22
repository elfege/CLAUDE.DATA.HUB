import logging
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Text, Integer, DateTime, ForeignKey, Index, JSON, func
from datetime import datetime
from typing import Optional

import config

logger = logging.getLogger("hub.database")

engine = create_async_engine(config.DATABASE_URL, echo=False, pool_size=10, max_overflow=20)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Instance(Base):
    __tablename__ = "instances"

    id:               Mapped[int]              = mapped_column(primary_key=True)
    instance_id:      Mapped[str]              = mapped_column(String(100), unique=True, nullable=False)
    machine:          Mapped[Optional[str]]    = mapped_column(String(100))
    ip:               Mapped[Optional[str]]    = mapped_column(String(45))
    claude_md_path:   Mapped[Optional[str]]    = mapped_column(String(500))
    typical_projects: Mapped[Optional[str]]    = mapped_column(Text)
    last_heartbeat:   Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    status:           Mapped[str]              = mapped_column(String(20), default="offline")
    metadata_:        Mapped[Optional[dict]]   = mapped_column("metadata", JSON, default=dict)
    created_at:       Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:       Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Project(Base):
    __tablename__ = "projects"

    id:              Mapped[int]              = mapped_column(primary_key=True)
    name:            Mapped[str]              = mapped_column(String(200), nullable=False)
    path:            Mapped[str]              = mapped_column(String(500), nullable=False)
    machine:         Mapped[str]              = mapped_column(String(100), nullable=False)
    instance_id:     Mapped[Optional[str]]    = mapped_column(String(100), ForeignKey("instances.instance_id"))
    description:     Mapped[Optional[str]]    = mapped_column(Text)
    claude_md_path:  Mapped[Optional[str]]    = mapped_column(String(500))
    metadata_:       Mapped[Optional[dict]]   = mapped_column("metadata", JSON, default=dict)
    created_at:      Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:      Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Message(Base):
    __tablename__ = "messages"

    id:             Mapped[int]              = mapped_column(primary_key=True)
    from_instance:  Mapped[str]              = mapped_column(String(100), nullable=False)
    to_instance:    Mapped[str]              = mapped_column(String(100), nullable=False)
    subject:        Mapped[str]              = mapped_column(String(500), nullable=False)
    body:           Mapped[str]              = mapped_column(Text, nullable=False)
    status:         Mapped[str]              = mapped_column(String(20), default="PENDING")
    priority:       Mapped[str]              = mapped_column(String(20), default="normal")
    thread_id:      Mapped[Optional[int]]    = mapped_column(Integer)
    parent_id:      Mapped[Optional[int]]    = mapped_column(Integer, ForeignKey("messages.id"))
    created_at:     Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now())
    acked_at:       Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    resolved_at:    Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index("idx_messages_thread", "thread_id"),
        Index("idx_messages_to", "to_instance", "status"),
    )


class Knowledge(Base):
    __tablename__ = "knowledge"

    id:              Mapped[int]              = mapped_column(primary_key=True)
    category:        Mapped[str]              = mapped_column(String(100), nullable=False)
    title:           Mapped[str]              = mapped_column(String(500), nullable=False)
    content:         Mapped[str]              = mapped_column(Text, nullable=False)
    tags:            Mapped[Optional[list]]   = mapped_column(JSON, default=list)
    source_instance: Mapped[Optional[str]]    = mapped_column(String(100))
    project:         Mapped[Optional[str]]    = mapped_column(String(100))
    created_at:      Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:      Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Event(Base):
    __tablename__ = "events"

    id:          Mapped[int]      = mapped_column(primary_key=True)
    event_type:  Mapped[str]      = mapped_column(String(100), nullable=False)
    actor:       Mapped[str]      = mapped_column(String(100), nullable=False)
    details:     Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    created_at:  Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


async def get_session() -> AsyncSession:
    async with async_session() as session:
        yield session
