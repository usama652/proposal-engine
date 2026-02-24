"""
Analytics Tasks — Celery Beat daily analytics aggregation
"""

import asyncio
from datetime import date, timedelta

import structlog
from sqlalchemy import func, select

from app.tasks.celery_app import celery_app

logger = structlog.get_logger(__name__)


def _run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="app.tasks.analytics_tasks.aggregate_daily_analytics")
def aggregate_daily_analytics():
    """
    Celery Beat task: runs every 24 hours to compute and store analytics snapshots.
    Pre-aggregates win rates, pipeline value, proposal volume, and lead conversion.
    """

    async def _aggregate():
        from app.database import AsyncSessionLocal
        from app.models.workspace import Workspace
        from app.models.proposal import Proposal, ProposalStatus
        from app.models.lead import Lead, LeadStage
        from app.models.analytics import WorkspaceAnalytics, AnalyticsPeriod

        target_date = date.today() - timedelta(days=1)
        logger.info("Running daily analytics aggregation", date=str(target_date))

        async with AsyncSessionLocal() as db:
            workspace_result = await db.execute(
                select(Workspace).where(Workspace.is_active == True)
            )
            workspaces = workspace_result.scalars().all()

            for workspace in workspaces:
                # Proposal stats
                prop_stats = await db.execute(
                    select(Proposal.status, func.count(Proposal.id).label("cnt"))
                    .where(
                        Proposal.workspace_id == workspace.id,
                        func.date(Proposal.created_at) == target_date,
                    )
                    .group_by(Proposal.status)
                )
                stats = {row.status: row.cnt for row in prop_stats}

                total_sent = sum(
                    stats.get(s, 0)
                    for s in (
                        ProposalStatus.SENT,
                        ProposalStatus.VIEWED,
                        ProposalStatus.SIGNED,
                        ProposalStatus.REJECTED,
                    )
                )
                total_signed = stats.get(ProposalStatus.SIGNED, 0)
                win_rate = round(total_signed / total_sent * 100 if total_sent > 0 else 0, 2)

                # Pipeline value
                pipeline_result = await db.execute(
                    select(func.sum(Proposal.total_value)).where(
                        Proposal.workspace_id == workspace.id,
                        Proposal.status.in_([
                            ProposalStatus.SENT, ProposalStatus.VIEWED, ProposalStatus.GENERATED
                        ]),
                    )
                )
                pipeline_value = float(pipeline_result.scalar() or 0)

                # Lead stats
                leads_added = await db.execute(
                    select(func.count(Lead.id)).where(
                        Lead.workspace_id == workspace.id,
                        func.date(Lead.created_at) == target_date,
                    )
                )
                leads_converted = await db.execute(
                    select(func.count(Lead.id)).where(
                        Lead.workspace_id == workspace.id,
                        Lead.stage == LeadStage.CLOSED_WON,
                        func.date(Lead.updated_at) == target_date,
                    )
                )

                snapshot = WorkspaceAnalytics(
                    workspace_id=workspace.id,
                    period=AnalyticsPeriod.DAILY,
                    period_date=target_date,
                    proposals_generated=stats.get(ProposalStatus.GENERATED, 0),
                    proposals_sent=stats.get(ProposalStatus.SENT, 0),
                    proposals_signed=total_signed,
                    proposals_rejected=stats.get(ProposalStatus.REJECTED, 0),
                    proposals_expired=stats.get(ProposalStatus.EXPIRED, 0),
                    pipeline_value=pipeline_value,
                    win_rate=win_rate,
                    leads_added=leads_added.scalar() or 0,
                    leads_converted=leads_converted.scalar() or 0,
                )
                db.add(snapshot)

            await db.commit()
            logger.info("Analytics aggregation complete", workspaces=len(workspaces))

    _run_async(_aggregate())
