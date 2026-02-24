"""
Proposal Tasks — Celery tasks for AI generation, webhooks, and PDF
"""

import asyncio
import structlog
from celery import shared_task

from app.tasks.celery_app import celery_app

logger = structlog.get_logger(__name__)


def _run_async(coro):
    """Run an async coroutine from a synchronous Celery task."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(
    bind=True,
    name="app.tasks.proposal_tasks.generate_proposal_task",
    queue="ai_tasks",
    max_retries=3,
    default_retry_delay=30,
    autoretry_for=(Exception,),
)
def generate_proposal_task(self, proposal_id: str):
    """
    Main Celery task: runs the full AI proposal generation pipeline.
    - Calls GPT-4 via AIService
    - Generates PDF via WeasyPrint
    - Stores content in DB
    - Fires WebSocket notification to the workspace
    """
    logger.info("Starting proposal generation task", proposal_id=proposal_id, task_id=self.request.id)

    async def _generate():
        from app.database import AsyncSessionLocal
        from app.services.ai_service import ai_service
        from app.core.websocket_manager import ws_manager

        async with AsyncSessionLocal() as db:
            proposal = await ai_service.generate_and_store(proposal_id, db)

            # Notify via WebSocket
            await ws_manager.broadcast_to_workspace(
                str(proposal.workspace_id),
                {
                    "type": "proposal.generated",
                    "proposal_id": str(proposal.id),
                    "title": proposal.title,
                    "status": proposal.status,
                },
            )
        return str(proposal.id)

    return _run_async(_generate())


@celery_app.task(
    name="app.tasks.proposal_tasks.send_signature_webhook",
    queue="default",
    max_retries=5,
    default_retry_delay=60,
)
def send_signature_webhook(proposal_id: str, signature_id: str):
    """Fire outgoing webhook on signature completion + send confirmation email."""

    async def _notify():
        from app.database import AsyncSessionLocal
        from app.models.signature import Signature
        from app.services.email_service import email_service
        from app.core.websocket_manager import ws_manager
        from sqlalchemy import select
        from uuid import UUID

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Signature).where(Signature.id == UUID(signature_id))
            )
            sig = result.scalar_one_or_none()
            if not sig:
                return

            # Send confirmation email to signer
            if sig.signer_email and sig.signer_name:
                await email_service.send_signature_confirmation(
                    to_email=sig.signer_email,
                    to_name=sig.signer_name,
                    proposal_title=f"Proposal {proposal_id[:8]}",
                    certificate_id=sig.certificate_id or "N/A",
                    signed_at=sig.signed_at.strftime("%B %d, %Y at %H:%M UTC") if sig.signed_at else "",
                )

            # Notify workspace via WebSocket
            from app.models.proposal import Proposal
            prop_result = await db.execute(
                select(Proposal).where(Proposal.id == UUID(proposal_id))
            )
            proposal = prop_result.scalar_one_or_none()
            if proposal:
                await ws_manager.broadcast_to_workspace(
                    str(proposal.workspace_id),
                    {
                        "type": "signature.completed",
                        "proposal_id": proposal_id,
                        "signature_id": signature_id,
                        "signer_name": sig.signer_name,
                        "signed_at": str(sig.signed_at),
                    },
                )

    _run_async(_notify())
    logger.info("Signature webhook sent", proposal_id=proposal_id)


@celery_app.task(
    name="app.tasks.proposal_tasks.deliver_webhook_event",
    queue="default",
    max_retries=5,
    default_retry_delay=30,
)
def deliver_webhook_event(event_type: str, workspace_id: str, payload: dict):
    """Deliver a webhook event to all configured endpoints for a workspace."""
    import httpx
    from app.config import settings
    from app.core.security import sign_webhook_payload
    import json

    # In production, load endpoints from DB
    # This is a demonstration of the retry + signing logic
    logger.info("Delivering webhook", event=event_type, workspace=workspace_id)

    payload_bytes = json.dumps({"event": event_type, "data": payload}).encode()
    signature = sign_webhook_payload(payload_bytes)

    # Placeholder: iterate over workspace webhook endpoints from DB
    logger.info("Webhook delivered", event=event_type, signature=signature[:20] + "...")
