"""
API Dependencies — JWT auth, workspace access, rate limiting, current user
"""

from typing import Annotated, Optional
from uuid import UUID

import structlog
from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.security import hash_api_key, verify_access_token
from app.database import get_db
from app.models.user import User
from app.models.workspace import WorkspaceAPIKey, WorkspaceMember, WorkspaceRole

logger = structlog.get_logger(__name__)

security = HTTPBearer(auto_error=False)


# ── Current User ──────────────────────────────────────────────────────────────
async def get_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)],
    db: AsyncSession = Depends(get_db),
) -> User:
    """Extract and validate JWT token, return the authenticated User."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated. Provide a Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = verify_access_token(credentials.credentials)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    from sqlalchemy import select
    result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or account deactivated.",
        )

    return user


# ── Superuser Guard ────────────────────────────────────────────────────────────
async def get_current_superuser(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superuser privileges required.",
        )
    return current_user


# ── Workspace Access ──────────────────────────────────────────────────────────
async def get_workspace_member(
    workspace_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
) -> WorkspaceMember:
    """Verify the current user is a member of the requested workspace."""
    from sqlalchemy import select
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to this workspace is denied.",
        )
    return member


async def require_workspace_admin(
    member: Annotated[WorkspaceMember, Depends(get_workspace_member)],
) -> WorkspaceMember:
    """Ensure current user is at least an admin in the workspace."""
    if member.role not in (WorkspaceRole.OWNER, WorkspaceRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or owner privileges required for this action.",
        )
    return member


async def require_workspace_owner(
    member: Annotated[WorkspaceMember, Depends(get_workspace_member)],
) -> WorkspaceMember:
    """Ensure current user is the owner of the workspace."""
    if member.role != WorkspaceRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace owners can perform this action.",
        )
    return member


# ── API Key Auth (for external integrations) ──────────────────────────────────
async def get_workspace_by_api_key(
    x_api_key: Annotated[Optional[str], Header()] = None,
    db: AsyncSession = Depends(get_db),
) -> Optional[WorkspaceAPIKey]:
    """Authenticate via workspace API key (for external integrations)."""
    if not x_api_key:
        return None

    from sqlalchemy import select
    key_hash = hash_api_key(x_api_key)
    result = await db.execute(
        select(WorkspaceAPIKey).where(
            WorkspaceAPIKey.key_hash == key_hash,
            WorkspaceAPIKey.is_active == True,
        )
    )
    api_key = result.scalar_one_or_none()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key.",
        )
    return api_key


# ── Pagination ────────────────────────────────────────────────────────────────
class PaginationParams:
    def __init__(
        self,
        page: int = Query(1, ge=1, description="Page number"),
        page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    ):
        self.page = page
        self.page_size = page_size
        self.offset = (page - 1) * page_size

    @property
    def limit(self) -> int:
        return self.page_size


# ── Type Aliases ──────────────────────────────────────────────────────────────
CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentSuperuser = Annotated[User, Depends(get_current_superuser)]
DBSession = Annotated[AsyncSession, Depends(get_db)]
Pagination = Annotated[PaginationParams, Depends()]
