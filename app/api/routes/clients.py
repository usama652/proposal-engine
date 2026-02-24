"""
Clients Routes — Full CRUD for client management
"""

import structlog
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select, func
from uuid import UUID

from app.api.deps import CurrentUser, DBSession, Pagination
from app.models.client import Client
from app.schemas.client import ClientCreate, ClientResponse, ClientUpdate, ClientListResponse

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.post(
    "/",
    response_model=ClientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new client",
)
async def create_client(
    payload: ClientCreate,
    current_user: CurrentUser,
    db: DBSession,
):
    """
    Create a new client profile in a workspace.
    Supports full brand guidelines (colors, fonts, logo, tone of voice).
    """
    client = Client(**payload.model_dump())
    db.add(client)
    await db.flush()
    await db.refresh(client)
    logger.info("Client created", client_id=str(client.id), name=client.company_name)
    return client


@router.get(
    "/",
    response_model=ClientListResponse,
    summary="List clients in a workspace",
)
async def list_clients(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
    pagination: Pagination,
    search: str = None,
    industry: str = None,
):
    """
    List all clients for a workspace with optional search and industry filter.
    Results are sorted by most recently updated.
    """
    query = select(Client).where(Client.workspace_id == workspace_id)
    if search:
        query = query.where(Client.company_name.ilike(f"%{search}%"))
    if industry:
        query = query.where(Client.industry == industry)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar()

    query = query.order_by(Client.updated_at.desc()).offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    clients = result.scalars().all()

    return ClientListResponse(items=clients, total=total, page=pagination.page, page_size=pagination.page_size)


@router.get(
    "/{client_id}",
    response_model=ClientResponse,
    summary="Get a client by ID",
)
async def get_client(client_id: UUID, current_user: CurrentUser, db: DBSession):
    result = await db.execute(select(Client).where(Client.id == client_id))
    client = result.scalar_one_or_none()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found.")
    return client


@router.put(
    "/{client_id}",
    response_model=ClientResponse,
    summary="Update a client",
)
async def update_client(
    client_id: UUID,
    payload: ClientUpdate,
    current_user: CurrentUser,
    db: DBSession,
):
    """Update client details, contacts, and brand guidelines."""
    result = await db.execute(select(Client).where(Client.id == client_id))
    client = result.scalar_one_or_none()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found.")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(client, field, value)

    await db.flush()
    await db.refresh(client)
    return client


@router.delete(
    "/{client_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a client",
)
async def delete_client(client_id: UUID, current_user: CurrentUser, db: DBSession):
    result = await db.execute(select(Client).where(Client.id == client_id))
    client = result.scalar_one_or_none()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found.")
    await db.delete(client)
    logger.info("Client deleted", client_id=str(client_id))
