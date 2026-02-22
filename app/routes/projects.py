import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_session, Project, Instance, Event
from schemas import ProjectCreate, ProjectOut

logger = logging.getLogger("hub.routes.projects")
router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("", response_model=ProjectOut)
async def create_project(proj: ProjectCreate, db: AsyncSession = Depends(get_session)):
    """Register a new project. Optionally creates/links an instance."""
    # Auto-generate instance_id if not provided
    instance_id = proj.instance_id
    if not instance_id:
        # Convention: machine-projectname (e.g., officewsl-tiles)
        clean_name = proj.name.lower().replace(" ", "-").replace("_", "-")
        instance_id = f"{proj.machine}-{clean_name}"

    # Auto-create instance if it doesn't exist
    result = await db.execute(select(Instance).where(Instance.instance_id == instance_id))
    if not result.scalar_one_or_none():
        new_inst = Instance(
            instance_id=instance_id,
            machine=proj.machine,
            claude_md_path=proj.claude_md_path or f"{proj.path}/CLAUDE.md",
            typical_projects=proj.name,
            status="offline",
        )
        db.add(new_inst)
        await db.flush()

    new_proj = Project(
        name=proj.name,
        path=proj.path,
        machine=proj.machine,
        instance_id=instance_id,
        description=proj.description,
        claude_md_path=proj.claude_md_path or f"{proj.path}/CLAUDE.md",
    )
    db.add(new_proj)
    await db.commit()
    await db.refresh(new_proj)

    # Audit
    db.add(Event(event_type="project_created", actor="user",
                 details={"name": proj.name, "path": proj.path, "machine": proj.machine,
                          "instance_id": instance_id}))
    await db.commit()

    return new_proj


@router.get("", response_model=list[ProjectOut])
async def list_projects(
    machine: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_session),
):
    """List all registered projects."""
    q = select(Project).order_by(Project.machine, Project.name)
    if machine:
        q = q.where(Project.machine == machine)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: int, db: AsyncSession = Depends(get_session)):
    """Get a specific project."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    proj = result.scalar_one_or_none()
    if not proj:
        raise HTTPException(404, f"Project {project_id} not found")
    return proj


@router.delete("/{project_id}")
async def delete_project(project_id: int, db: AsyncSession = Depends(get_session)):
    """Remove a project from the registry."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    proj = result.scalar_one_or_none()
    if not proj:
        raise HTTPException(404, f"Project {project_id} not found")
    await db.delete(proj)
    await db.commit()
    return {"status": "deleted", "id": project_id, "name": proj.name}
