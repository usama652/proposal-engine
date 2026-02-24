"""
Signatures Routes — E-signature workflow, signing page, completion
"""

from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select
from uuid import UUID

from app.api.deps import CurrentUser, DBSession
from app.models.proposal import Proposal, ProposalStatus
from app.models.signature import Signature, SignatureStatus
from app.core.signature_engine import signature_engine
from app.core.pdf_generator import pdf_generator
from app.schemas.signature import (
    SignatureCreate,
    SignatureResponse,
    SignatureSubmit,
    SignatureStatusResponse,
)
from app.tasks.proposal_tasks import send_signature_webhook

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.post(
    "/proposals/{proposal_id}/send",
    response_model=SignatureResponse,
    status_code=201,
    summary="Generate and send a signing link for a proposal",
)
async def create_signing_link(
    proposal_id: UUID,
    payload: SignatureCreate,
    current_user: CurrentUser,
    db: DBSession,
):
    """
    Generate a unique signing link for a proposal and send it to the client.

    - The link is valid for 30 days by default
    - Sends an email to the signer with the signing URL
    - Tracks opens, timestamps, and IP addresses
    """
    # Ensure proposal exists and is in a sendable state
    result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    if proposal.status not in (ProposalStatus.GENERATED, ProposalStatus.SENT):
        raise HTTPException(
            status_code=400,
            detail=f"Proposal must be in GENERATED or SENT status to send for signing. Current: {proposal.status}",
        )

    # Check if signature already exists
    sig_result = await db.execute(select(Signature).where(Signature.proposal_id == proposal_id))
    existing = sig_result.scalar_one_or_none()
    if existing and existing.status == SignatureStatus.SIGNED:
        raise HTTPException(status_code=400, detail="This proposal has already been signed.")

    # Generate signing token
    signing_data = signature_engine.generate_signing_link(
        proposal_id=str(proposal_id),
        client_email=payload.signer_email,
        expires_in_days=payload.expires_in_days or 30,
    )

    if existing:
        # Re-send: update the existing record
        existing.signing_token = signing_data["token"]
        existing.signing_url = signing_data["signing_url"]
        existing.expires_at = signing_data["expires_at"]
        existing.signer_name = payload.signer_name
        existing.signer_email = payload.signer_email
        existing.status = SignatureStatus.PENDING
        signature = existing
    else:
        signature = Signature(
            proposal_id=proposal_id,
            signing_token=signing_data["token"],
            signing_url=signing_data["signing_url"],
            expires_at=signing_data["expires_at"],
            signer_name=payload.signer_name,
            signer_email=payload.signer_email,
            signer_title=payload.signer_title,
            status=SignatureStatus.PENDING,
        )
        db.add(signature)

    # Update proposal status
    proposal.status = ProposalStatus.SENT
    proposal.sent_at = datetime.now(timezone.utc)

    await db.flush()
    await db.refresh(signature)

    logger.info(
        "Signing link created",
        proposal_id=str(proposal_id),
        signer=payload.signer_email,
        signing_url=signing_data["signing_url"],
    )
    return signature


@router.get(
    "/sign/{token}",
    response_model=SignatureStatusResponse,
    summary="Get signing page data (public — no auth required)",
)
async def get_signing_page(token: str, request: Request, db: DBSession):
    """
    Public endpoint used by the signing page to load proposal data.
    Tracks first open and records IP address.
    """
    result = await db.execute(select(Signature).where(Signature.signing_token == token))
    signature = result.scalar_one_or_none()
    if not signature:
        raise HTTPException(status_code=404, detail="Invalid signing link.")

    # Check expiry
    if signature_engine.is_token_expired(signature.expires_at):
        signature.status = SignatureStatus.EXPIRED
        await db.flush()
        raise HTTPException(status_code=410, detail="This signing link has expired.")

    # Track first open
    if signature.status == SignatureStatus.PENDING:
        signature.status = SignatureStatus.OPENED
        signature.opened_at = datetime.now(timezone.utc)
        signature.ip_address = request.client.host

        # Update proposal status
        proposal_result = await db.execute(
            select(Proposal).where(Proposal.id == signature.proposal_id)
        )
        proposal = proposal_result.scalar_one_or_none()
        if proposal:
            proposal.status = ProposalStatus.VIEWED
            proposal.view_count += 1
            if not proposal.first_viewed_at:
                proposal.first_viewed_at = datetime.now(timezone.utc)
            proposal.last_viewed_at = datetime.now(timezone.utc)
        await db.flush()

    return signature


@router.post(
    "/sign/{token}/submit",
    response_model=SignatureResponse,
    summary="Submit a completed signature (public — no auth required)",
)
async def submit_signature(token: str, payload: SignatureSubmit, request: Request, db: DBSession):
    """
    Submit the completed signature drawing/typing from the client-side signing page.

    - Validates the PNG signature image
    - Records the signing event with IP + user agent
    - Generates a certificate of completion PDF
    - Fires the webhook for signature completion
    """
    result = await db.execute(select(Signature).where(Signature.signing_token == token))
    signature = result.scalar_one_or_none()
    if not signature:
        raise HTTPException(status_code=404, detail="Invalid signing link.")

    if signature_engine.is_token_expired(signature.expires_at):
        raise HTTPException(status_code=410, detail="Signing link has expired.")

    if signature.status == SignatureStatus.SIGNED:
        raise HTTPException(status_code=400, detail="This proposal has already been signed.")

    # Validate signature image
    if not signature_engine.validate_signature_image(payload.signature_image_b64):
        raise HTTPException(status_code=400, detail="Invalid signature image. Must be a base64-encoded PNG.")

    signed_at = datetime.now(timezone.utc)
    cert_data = signature_engine.build_certificate_data(
        proposal_id=str(signature.proposal_id),
        signer_name=payload.signer_name,
        signer_email=payload.signer_email,
        signed_at=signed_at,
        ip_address=request.client.host,
        user_agent=request.headers.get("user-agent", ""),
        signature_image_b64=payload.signature_image_b64,
    )

    # Update signature record
    signature.status = SignatureStatus.SIGNED
    signature.signer_name = payload.signer_name
    signature.signer_email = payload.signer_email
    signature.signer_title = payload.signer_title
    signature.signature_image_b64 = payload.signature_image_b64
    signature.signed_at = signed_at
    signature.ip_address = request.client.host
    signature.user_agent = request.headers.get("user-agent", "")
    signature.certificate_id = cert_data["certificate_id"]
    signature.integrity_hash = cert_data["integrity_hash"]

    # Update proposal status
    proposal_result = await db.execute(
        select(Proposal).where(Proposal.id == signature.proposal_id)
    )
    proposal = proposal_result.scalar_one_or_none()
    if proposal:
        proposal.status = ProposalStatus.SIGNED

    await db.flush()
    await db.refresh(signature)

    # Generate certificate PDF and fire webhook (non-blocking)
    send_signature_webhook.delay(str(signature.proposal_id), str(signature.id))

    logger.info(
        "Proposal signed",
        proposal_id=str(signature.proposal_id),
        signer=payload.signer_email,
        cert_id=cert_data["certificate_id"],
    )
    return signature


@router.get(
    "/{signature_id}",
    response_model=SignatureResponse,
    summary="Get signature details by ID",
)
async def get_signature(signature_id: UUID, current_user: CurrentUser, db: DBSession):
    result = await db.execute(select(Signature).where(Signature.id == signature_id))
    signature = result.scalar_one_or_none()
    if not signature:
        raise HTTPException(status_code=404, detail="Signature not found.")
    return signature
