"""
Email Tasks — Celery tasks for async email sending
"""

import asyncio
import structlog
from app.tasks.celery_app import celery_app

logger = structlog.get_logger(__name__)


def _run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(
    name="app.tasks.email_tasks.send_proposal_email",
    queue="email_tasks",
    max_retries=3,
    default_retry_delay=60,
)
def send_proposal_email(
    to_email: str,
    to_name: str,
    proposer_name: str,
    proposal_title: str,
    signing_url: str,
    expires_at: str,
):
    """Send the signing link email to a client (async via Celery)."""

    async def _send():
        from app.services.email_service import email_service
        await email_service.send_proposal_link_email(
            to_email=to_email,
            to_name=to_name,
            proposer_name=proposer_name,
            proposal_title=proposal_title,
            signing_url=signing_url,
            expires_at=expires_at,
        )

    _run_async(_send())
    logger.info("Proposal email task complete", to=to_email)


@celery_app.task(
    name="app.tasks.email_tasks.send_generic_email",
    queue="email_tasks",
    max_retries=3,
)
def send_generic_email(to_email: str, to_name: str, subject: str, html_body: str):
    """Generic async email task."""

    async def _send():
        from app.services.email_service import email_service
        await email_service.send_email(
            to_email=to_email,
            to_name=to_name,
            subject=subject,
            html_body=html_body,
        )

    _run_async(_send())
