"""
Webhooks Routes — Outgoing webhook configuration and delivery logs
"""

import hashlib
import hmac
from datetime import datetime

import structlog
from fastapi import APIRouter, Header, HTTPException, Request, status
from sqlalchemy import select
from uuid import UUID

from app.api.deps import CurrentUser, DBSession
from app.config import settings

logger = structlog.get_logger(__name__)
router = APIRouter()

# In a real system, webhook configs and logs are stored in DB
# These endpoints manage workspace webhook configurations


@router.post(
    "/verify",
    summary="Verify incoming webhook signature (for 3rd parties calling us)",
)
async def verify_webhook(
    request: Request,
    x_signature: str = Header(None, alias="X-Proposal-Signature"),
):
    """
    Verify that an incoming webhook from our platform is legitimate.
    Used by external services to validate the payload signature.
    """
    if not x_signature:
        raise HTTPException(status_code=400, detail="Missing X-Proposal-Signature header.")

    body = await request.body()
    expected = hmac.new(
        settings.WEBHOOK_SECRET.encode(),
        msg=body,
        digestmod=hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(f"sha256={expected}", x_signature):
        raise HTTPException(status_code=401, detail="Invalid webhook signature.")

    return {"verified": True, "message": "Signature is valid."}


@router.post(
    "/test/{event_type}",
    summary="Send a test webhook event",
)
async def send_test_webhook(
    event_type: str,
    current_user: CurrentUser,
    workspace_id: UUID = None,
):
    """
    Trigger a test webhook delivery to all configured endpoints for a workspace.
    Useful for integration testing.
    """
    from app.tasks.proposal_tasks import deliver_webhook_event
    deliver_webhook_event.delay(
        event_type=event_type,
        workspace_id=str(workspace_id) if workspace_id else None,
        payload={"test": True, "event": event_type, "triggered_by": str(current_user.id)},
    )
    return {"message": f"Test webhook event '{event_type}' queued for delivery."}


@router.get(
    "/events",
    summary="List available webhook event types",
)
async def list_webhook_events():
    """Returns all webhook event types that can be subscribed to."""
    return {
        "events": [
            {
                "event": "proposal.generated",
                "description": "Fired when a proposal finishes AI generation",
                "payload": {"proposal_id": "uuid", "status": "generated"},
            },
            {
                "event": "proposal.sent",
                "description": "Fired when a proposal is sent to a client",
                "payload": {"proposal_id": "uuid", "signer_email": "string"},
            },
            {
                "event": "proposal.viewed",
                "description": "Fired when a client opens the proposal",
                "payload": {"proposal_id": "uuid", "ip_address": "string"},
            },
            {
                "event": "signature.completed",
                "description": "Fired when a proposal is signed",
                "payload": {
                    "proposal_id": "uuid",
                    "signature_id": "uuid",
                    "signer_name": "string",
                    "signed_at": "iso8601",
                },
            },
            {
                "event": "proposal.expired",
                "description": "Fired when a proposal signing link expires",
                "payload": {"proposal_id": "uuid", "expired_at": "iso8601"},
            },
            {
                "event": "lead.stage_changed",
                "description": "Fired when a lead changes pipeline stage",
                "payload": {"lead_id": "uuid", "old_stage": "string", "new_stage": "string"},
            },
        ]
    }
