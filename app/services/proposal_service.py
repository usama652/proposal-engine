"""
Proposal Service — Business logic for proposal creation and AI generation queueing
"""

import shortuuid
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID

from app.models.proposal import Proposal, ProposalStatus
from app.models.proposal_version import ProposalVersion
from app.models.client import Client
from app.models.template import Template
from app.schemas.proposal import ProposalGenerateRequest

logger = structlog.get_logger(__name__)


class ProposalService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_and_queue_generation(
        self, *, payload: ProposalGenerateRequest, user_id: UUID
    ) -> Proposal:
        """
        Create a proposal record and queue it for AI generation via Celery.
        Returns the proposal in GENERATING status immediately.
        """
        # Verify client exists
        client_result = await self.db.execute(
            select(Client).where(Client.id == payload.client_id)
        )
        client = client_result.scalar_one_or_none()
        if not client:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Client not found.")

        # Auto-generate a meaningful title
        title = f"{client.company_name} — {payload.service_type} Proposal"

        proposal = Proposal(
            workspace_id=client.workspace_id,
            client_id=payload.client_id,
            lead_id=payload.lead_id,
            template_id=payload.template_id,
            created_by=user_id,
            title=title,
            status=ProposalStatus.GENERATING,
            service_type=payload.service_type,
            budget_range=payload.budget_range,
            timeline=payload.timeline,
            tone=payload.tone,
            language=payload.language,
            custom_instructions=payload.custom_instructions,
        )
        self.db.add(proposal)
        await self.db.flush()
        await self.db.refresh(proposal)

        # Queue the Celery task
        from app.tasks.proposal_tasks import generate_proposal_task
        task = generate_proposal_task.delay(str(proposal.id))

        # Store task ID for status polling
        proposal.celery_task_id = task.id
        await self.db.flush()

        logger.info(
            "Proposal queued for generation",
            proposal_id=str(proposal.id),
            task_id=task.id,
            client=client.company_name,
        )
        return proposal

    async def create_version_snapshot(
        self, *, proposal: Proposal, change_summary: str = None
    ) -> ProposalVersion:
        """Save a version snapshot of the current proposal content."""
        version = ProposalVersion(
            proposal_id=proposal.id,
            version_number=proposal.current_version,
            content_json=proposal.content_json,
            content_html=proposal.content_html,
            pdf_path=proposal.pdf_path,
            tokens_used=proposal.tokens_used,
            model_used=proposal.model_used,
            change_summary=change_summary or f"Version {proposal.current_version}",
            generation_params={
                "tone": proposal.tone,
                "language": proposal.language,
                "service_type": proposal.service_type,
            },
            created_by=proposal.created_by,
        )
        self.db.add(version)
        await self.db.flush()
        return version
