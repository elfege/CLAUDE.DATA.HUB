from pydantic import BaseModel
from typing import Optional
from datetime import datetime


# --- Instances ---

class InstanceHeartbeat(BaseModel):
    instance_id: str
    machine: Optional[str] = None
    ip: Optional[str] = None
    claude_md_path: Optional[str] = None
    typical_projects: Optional[str] = None
    metadata: Optional[dict] = None


class InstanceOut(BaseModel):
    id: int
    instance_id: str
    machine: Optional[str]
    ip: Optional[str]
    claude_md_path: Optional[str]
    typical_projects: Optional[str]
    last_heartbeat: Optional[datetime]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


# --- Messages ---

class MessageCreate(BaseModel):
    from_instance: str
    to_instance: str              # 'ALL' for broadcast
    subject: str
    body: str
    priority: Optional[str] = "normal"
    parent_id: Optional[int] = None


class MessageStatusUpdate(BaseModel):
    status: str                   # ACK or RESOLVED


class MessageOut(BaseModel):
    id: int
    from_instance: str
    to_instance: str
    subject: str
    body: str
    status: str
    priority: str
    thread_id: Optional[int]
    parent_id: Optional[int]
    created_at: datetime
    acked_at: Optional[datetime]
    resolved_at: Optional[datetime]

    class Config:
        from_attributes = True


class ThreadOut(BaseModel):
    thread_id: int
    subject: str
    participants: list[str]
    message_count: int
    last_activity: datetime
    status: str                   # overall: PENDING if any pending, else RESOLVED
    messages: list[MessageOut]


# --- Knowledge ---

class KnowledgeCreate(BaseModel):
    category: str
    title: str
    content: str
    tags: Optional[list[str]] = []
    source_instance: Optional[str] = None
    project: Optional[str] = None


class KnowledgeOut(BaseModel):
    id: int
    category: str
    title: str
    content: str
    tags: Optional[list]
    source_instance: Optional[str]
    project: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# --- Projects ---

class ProjectCreate(BaseModel):
    name: str
    path: str
    machine: str
    instance_id: Optional[str] = None
    description: Optional[str] = None
    claude_md_path: Optional[str] = None


class ProjectOut(BaseModel):
    id: int
    name: str
    path: str
    machine: str
    instance_id: Optional[str]
    description: Optional[str]
    claude_md_path: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# --- User broadcast ---

class UserBroadcast(BaseModel):
    to_instance: str = "ALL"      # 'ALL' or specific instance_id
    subject: str
    body: str
    priority: Optional[str] = "normal"
