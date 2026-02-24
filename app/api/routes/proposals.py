"""
Proposals Routes — AI generation, CRUD, versioning, status polling
"""

import structlog
from fastapi import APIRouter, BackgroundTasks, HTTPException, Path, status
from sqlalchemy import select, func
from uuid import UUID

from app.api.deps import CurrentUser, DBSession, Pagination
from app.models.proposal import Proposal, ProposalStatus
from app.models.proposal_version import ProposalVersion
from app.models.client import Client
from app.schemas.proposal import (
    ProposalCreateRequest,
    ProposalGenerateRequest,
    ProposalResponse,
    ProposalSummary,
    ProposalVersionResponse,
    ProposalListResponse,
)
from app.services.proposal_service import ProposalService

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.post(
    "/generate",
    response_model=ProposalResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate an AI-powered proposal",
)
async def generate_proposal(
    payload: ProposalGenerateRequest,
    current_user: CurrentUser,
    db: DBSession,
    background_tasks: BackgroundTasks,
):
    """
    Triggers AI proposal generation (async via Celery).

    - GPT-4 generates all proposal sections in the specified language and tone
    - Returns immediately with a GENERATING status and a task ID
    - Poll `/proposals/{id}/status` to check generation progress
    - Supports English, Italian, Spanish, French, and German
    """
    service = ProposalService(db)
    proposal = await service.create_and_queue_generation(
        payload=payload,
        user_id=current_user.id,
    )
    logger.info("Proposal generation queued", proposal_id=str(proposal.id), user=str(current_user.id))
    return proposal


@router.get(
    "/{proposal_id}/status",
    summary="Poll proposal generation status",
)
async def get_proposal_status(
    proposal_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """
    Poll the status of an in-progress proposal generation task.

    Returns: status, celery_task_id, and estimated completion.
    """
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    return {
        "proposal_id": str(proposal.id),
        "status": proposal.status,
        "celery_task_id": proposal.celery_task_id,
        "title": proposal.title,
        "created_at": proposal.created_at,
        "updated_at": proposal.updated_at,
    }


@router.get(
    "/",
    response_model=ProposalListResponse,
    summary="List proposals",
)
async def list_proposals(
    current_user: CurrentUser,
    db: DBSession,
    pagination: Pagination,
    workspace_id: UUID = None,
    client_id: UUID = None,
    status: ProposalStatus = None,
):
    """
    List proposals with optional filters.
    Supports pagination, filtering by workspace, client, or status.
    """
    query = select(Proposal)
    if workspace_id:
        query = query.where(Proposal.workspace_id == workspace_id)
    if client_id:
        query = query.where(Proposal.client_id == client_id)
    if status:
        query = query.where(Proposal.status == status)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar()

    query = query.order_by(Proposal.created_at.desc()).offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    proposals = result.scalars().all()

    return ProposalListResponse(
        items=proposals,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get(
    "/{proposal_id}",
    response_model=ProposalResponse,
    summary="Get proposal details",
)
async def get_proposal(
    proposal_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Fetch a single proposal with full content."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")
    return proposal


@router.delete(
    "/{proposal_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a proposal",
)
async def delete_proposal(
    proposal_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Permanently delete a proposal and all its versions."""
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")
    await db.delete(proposal)
    logger.info("Proposal deleted", proposal_id=str(proposal_id), user=str(current_user.id))


# ── Versioning ────────────────────────────────────────────────────────────────
@router.get(
    "/{proposal_id}/versions",
    response_model=list[ProposalVersionResponse],
    summary="List all versions of a proposal",
)
async def list_proposal_versions(
    proposal_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
):
    """Return the full version history for a proposal, newest first."""
    result = await db.execute(
        select(ProposalVersion)
        .where(ProposalVersion.proposal_id == proposal_id)
        .order_by(ProposalVersion.version_number.desc())
    )
    return result.scalars().all()


@router.post(
    "/{proposal_id}/restore/{version_number}",
    response_model=ProposalResponse,
    summary="Restore a previous proposal version",
)
async def restore_proposal_version(
    proposal_id: UUID,
    version_number: int,
    current_user: CurrentUser,
    db: DBSession,
):
    """Restore a proposal to a specific historical version."""
    result = await db.execute(
        select(ProposalVersion).where(
            ProposalVersion.proposal_id == proposal_id,
            ProposalVersion.version_number == version_number,
        )
    )
    version = result.scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="Version not found.")

    proposal_result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = proposal_result.scalar_one_or_none()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    # Restore content from version
    proposal.content_json = version.content_json
    proposal.content_html = version.content_html
    proposal.status = ProposalStatus.GENERATED

    await db.flush()
    await db.refresh(proposal)
    logger.info("Proposal restored", proposal_id=str(proposal_id), version=version_number)
    return proposal
