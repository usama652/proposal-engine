"""
Analytics Routes — Win rates, pipeline value, conversion metrics
"""

from datetime import date, timedelta

import structlog
from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select
from uuid import UUID

from app.api.deps import CurrentUser, DBSession
from app.models.analytics import WorkspaceAnalytics
from app.models.proposal import Proposal, ProposalStatus
from app.models.lead import Lead, LeadStage

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.get(
    "/workspaces/{workspace_id}/overview",
    summary="Get analytics overview for a workspace",
)
async def get_analytics_overview(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
    days: int = 30,
):
    """
    Returns a comprehensive analytics overview for the specified workspace.

    Includes:
    - Proposal win rate
    - Pipeline value
    - Monthly volume
    - Top templates
    - Lead conversion by source
    """
    since = date.today() - timedelta(days=days)

    # Proposal stats
    proposal_stats = await db.execute(
        select(
            Proposal.status,
            func.count(Proposal.id).label("count"),
            func.sum(Proposal.total_value).label("total_value"),
        )
        .where(
            Proposal.workspace_id == workspace_id,
            Proposal.created_at >= since,
        )
        .group_by(Proposal.status)
    )
    stats = {row.status: {"count": row.count, "value": float(row.total_value or 0)} for row in proposal_stats}

    total_sent = sum(
        stats.get(s, {}).get("count", 0)
        for s in (ProposalStatus.SENT, ProposalStatus.VIEWED, ProposalStatus.SIGNED, ProposalStatus.REJECTED)
    )
    total_signed = stats.get(ProposalStatus.SIGNED, {}).get("count", 0)
    win_rate = round((total_signed / total_sent * 100) if total_sent > 0 else 0, 1)

    # Pipeline value (all non-closed proposals)
    pipeline = sum(
        stats.get(s, {}).get("value", 0)
        for s in (ProposalStatus.SENT, ProposalStatus.VIEWED, ProposalStatus.GENERATED)
    )

    # Lead stats
    lead_stats = await db.execute(
        select(Lead.stage, func.count(Lead.id).label("count"))
        .where(Lead.workspace_id == workspace_id)
        .group_by(Lead.stage)
    )
    leads_by_stage = {row.stage: row.count for row in lead_stats}

    return {
        "workspace_id": str(workspace_id),
        "period_days": days,
        "proposals": {
            "by_status": {k: v for k, v in stats.items()},
            "win_rate_percent": win_rate,
            "pipeline_value": pipeline,
            "closed_won_value": stats.get(ProposalStatus.SIGNED, {}).get("value", 0),
        },
        "leads": {
            "by_stage": {str(k): v for k, v in leads_by_stage.items()},
            "total": sum(leads_by_stage.values()),
        },
    }


@router.get(
    "/workspaces/{workspace_id}/timeline",
    summary="Get daily proposal volume timeline",
)
async def get_proposal_timeline(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
    days: int = 30,
):
    """Returns daily proposal generation counts for charting."""
    result = await db.execute(
        select(
            func.date(Proposal.created_at).label("date"),
            func.count(Proposal.id).label("count"),
        )
        .where(
            Proposal.workspace_id == workspace_id,
            Proposal.created_at >= date.today() - timedelta(days=days),
        )
        .group_by(func.date(Proposal.created_at))
        .order_by(func.date(Proposal.created_at))
    )
    return [{"date": str(row.date), "count": row.count} for row in result]


@router.get(
    "/workspaces/{workspace_id}/snapshots",
    summary="Get pre-aggregated analytics snapshots",
)
async def get_analytics_snapshots(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
    limit: int = 30,
):
    """Returns the most recent daily analytics snapshots computed by Celery Beat."""
    result = await db.execute(
        select(WorkspaceAnalytics)
        .where(WorkspaceAnalytics.workspace_id == workspace_id)
        .order_by(WorkspaceAnalytics.period_date.desc())
        .limit(limit)
    )
    return result.scalars().all()
