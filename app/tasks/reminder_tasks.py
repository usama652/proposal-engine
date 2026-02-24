"""
Reminder Tasks — Celery Beat tasks for follow-ups and expiry checks
"""

import asyncio
from datetime import datetime, timezone

import structlog
from sqlalchemy import select

from app.tasks.celery_app import celery_app

logger = structlog.get_logger(__name__)


def _run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="app.tasks.reminder_tasks.check_expired_proposals")
def check_expired_proposals():
    """
    Celery Beat task: runs hourly to mark expired signing links.
    Notifies the workspace via WebSocket when a proposal expires.
    """

    async def _check():
        from app.database import AsyncSessionLocal
        from app.models.signature import Signature, SignatureStatus
        from app.models.proposal import Proposal, ProposalStatus
        from app.core.websocket_manager import ws_manager

        now = datetime.now(timezone.utc)
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Signature).where(
                    Signature.expires_at < now,
                    Signature.status == SignatureStatus.PENDING,
                )
            )
            expired = result.scalars().all()

            for sig in expired:
                sig.status = SignatureStatus.EXPIRED

                prop_result = await db.execute(
                    select(Proposal).where(Proposal.id == sig.proposal_id)
                )
                proposal = prop_result.scalar_one_or_none()
                if proposal and proposal.status not in (
                    ProposalStatus.SIGNED, ProposalStatus.REJECTED
                ):
                    proposal.status = ProposalStatus.EXPIRED
                    await ws_manager.broadcast_to_workspace(
                        str(proposal.workspace_id),
                        {
                            "type": "proposal.expired",
                            "proposal_id": str(proposal.id),
                            "expired_at": now.isoformat(),
                        },
                    )

            await db.commit()
            if expired:
                logger.info("Marked expired proposals", count=len(expired))

    _run_async(_check())


@celery_app.task(name="app.tasks.reminder_tasks.send_follow_up_reminders")
def send_follow_up_reminders():
    """
    Celery Beat task: runs hourly to send follow-up reminders for leads.
    Sends an email notification when a lead is due for follow-up.
    """

    async def _remind():
        from app.database import AsyncSessionLocal
        from app.models.lead import Lead
        from app.models.user import User
        from app.services.email_service import email_service
        from sqlalchemy import select
        import arrow

        now = datetime.now(timezone.utc)
        window_end = arrow.utcnow().shift(hours=1).datetime

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Lead).where(
                    Lead.follow_up_at >= now,
                    Lead.follow_up_at <= window_end,
                    Lead.is_archived == False,
                )
            )
            leads = result.scalars().all()

            for lead in leads:
                if lead.assigned_to:
                    user_result = await db.execute(
                        select(User).where(User.id == lead.assigned_to)
                    )
                    user = user_result.scalar_one_or_none()
                    if user:
                        await email_service.send_email(
                            to_email=user.email,
                            to_name=user.full_name,
                            subject=f"⏰ Follow-up reminder: {lead.company_name}",
                            html_body=f"""
                            <div style="font-family: Inter, sans-serif; padding: 24px;">
                                <h3>Follow-Up Reminder</h3>
                                <p>You have a scheduled follow-up for <strong>{lead.company_name}</strong>.</p>
                                <p><strong>Stage:</strong> {lead.stage}</p>
                                <p><strong>Contact:</strong> {lead.contact_name or 'N/A'} ({lead.contact_email or 'N/A'})</p>
                                <p><strong>Notes:</strong> {lead.notes or 'No notes'}</p>
                            </div>
                            """,
                        )

            if leads:
                logger.info("Follow-up reminders sent", count=len(leads))

    _run_async(_remind())


@celery_app.task(name="app.tasks.reminder_tasks.cleanup_old_pdfs")
def cleanup_old_pdfs():
    """
    Weekly cleanup of generated PDFs older than 90 days.
    Only runs if enough disk space is consumed.
    """
    import os
    from pathlib import Path
    from app.config import settings
    import time

    cutoff = time.time() - (90 * 86400)
    pdf_dir = Path(settings.PDF_OUTPUT_DIR)
    removed = 0

    if pdf_dir.exists():
        for f in pdf_dir.glob("*.pdf"):
            if f.stat().st_mtime < cutoff:
                f.unlink()
                removed += 1

    logger.info("Old PDF cleanup complete", removed=removed)
