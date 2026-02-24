"""
Workspaces Routes — Multi-tenant workspace management with RBAC
"""

import structlog
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from uuid import UUID

from app.api.deps import CurrentUser, DBSession
from app.core.security import generate_api_key
from app.models.workspace import Workspace, WorkspaceAPIKey, WorkspaceMember, WorkspaceRole
from app.schemas.workspace import (
    WorkspaceCreate,
    WorkspaceResponse,
    WorkspaceUpdate,
    WorkspaceInvite,
    APIKeyCreate,
    APIKeyResponse,
)
from python_slugify import slugify

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.post("/", response_model=WorkspaceResponse, status_code=201, summary="Create a workspace")
async def create_workspace(payload: WorkspaceCreate, current_user: CurrentUser, db: DBSession):
    """
    Create a new workspace. The creating user becomes the OWNER.
    Workspace slug is auto-generated from the name.
    """
    slug = slugify(payload.name)
    result = await db.execute(select(Workspace).where(Workspace.slug == slug))
    if result.scalar_one_or_none():
        slug = f"{slug}-{str(current_user.id)[:8]}"

    workspace = Workspace(
        name=payload.name,
        slug=slug,
        description=payload.description,
        logo_url=payload.logo_url,
        primary_color=payload.primary_color,
        secondary_color=payload.secondary_color,
    )
    db.add(workspace)
    await db.flush()

    member = WorkspaceMember(
        workspace_id=workspace.id,
        user_id=current_user.id,
        role=WorkspaceRole.OWNER,
    )
    db.add(member)
    await db.flush()
    await db.refresh(workspace)

    logger.info("Workspace created", workspace_id=str(workspace.id), name=workspace.name)
    return workspace


@router.get("/", response_model=list[WorkspaceResponse], summary="List my workspaces")
async def list_workspaces(current_user: CurrentUser, db: DBSession):
    """Return all workspaces the current user belongs to."""
    result = await db.execute(
        select(Workspace)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == current_user.id, Workspace.is_active == True)
    )
    return result.scalars().all()


@router.get("/{workspace_id}", response_model=WorkspaceResponse, summary="Get workspace details")
async def get_workspace(workspace_id: UUID, current_user: CurrentUser, db: DBSession):
    result = await db.execute(select(Workspace).where(Workspace.id == workspace_id))
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return workspace


@router.put("/{workspace_id}", response_model=WorkspaceResponse, summary="Update workspace settings")
async def update_workspace(
    workspace_id: UUID, payload: WorkspaceUpdate, current_user: CurrentUser, db: DBSession
):
    result = await db.execute(select(Workspace).where(Workspace.id == workspace_id))
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(workspace, field, value)
    await db.flush()
    await db.refresh(workspace)
    return workspace


@router.post("/{workspace_id}/invite", status_code=200, summary="Invite a user to workspace")
async def invite_member(
    workspace_id: UUID, payload: WorkspaceInvite, current_user: CurrentUser, db: DBSession
):
    """Invite a user by email with a specified role."""
    from app.models.user import User
    user_result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="No account found with that email.")

    existing = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user.id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="User is already a member of this workspace.")

    member = WorkspaceMember(workspace_id=workspace_id, user_id=user.id, role=payload.role)
    db.add(member)
    logger.info("Member invited", workspace_id=str(workspace_id), user=payload.email, role=payload.role)
    return {"message": f"User {payload.email} added as {payload.role}"}


# ── API Keys ──────────────────────────────────────────────────────────────────
@router.post(
    "/{workspace_id}/api-keys",
    response_model=APIKeyResponse,
    status_code=201,
    summary="Create a workspace API key",
)
async def create_api_key(
    workspace_id: UUID, payload: APIKeyCreate, current_user: CurrentUser, db: DBSession
):
    """
    Generate a new workspace-level API key for external integrations.
    **The raw key is only returned once. Store it securely.**
    """
    raw_key, key_hash = generate_api_key()
    api_key = WorkspaceAPIKey(
        workspace_id=workspace_id,
        name=payload.name,
        key_hash=key_hash,
        key_prefix=raw_key[:10],
        expires_at=payload.expires_at,
    )
    db.add(api_key)
    await db.flush()
    await db.refresh(api_key)

    logger.info("API key created", workspace_id=str(workspace_id), name=payload.name)
    return APIKeyResponse(**api_key.__dict__, raw_key=raw_key)


@router.delete(
    "/{workspace_id}/api-keys/{key_id}",
    status_code=204,
    summary="Revoke a workspace API key",
)
async def revoke_api_key(
    workspace_id: UUID, key_id: UUID, current_user: CurrentUser, db: DBSession
):
    result = await db.execute(
        select(WorkspaceAPIKey).where(
            WorkspaceAPIKey.id == key_id, WorkspaceAPIKey.workspace_id == workspace_id
        )
    )
    key = result.scalar_one_or_none()
    if not key:
        raise HTTPException(status_code=404, detail="API key not found.")
    key.is_active = False
    logger.info("API key revoked", key_id=str(key_id))
