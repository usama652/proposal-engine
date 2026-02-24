"""
AI Service — Orchestrates ai_engine + PDF generation for async Celery tasks
"""

import asyncio
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID

from app.core.ai_engine import ai_engine
from app.core.pdf_generator import pdf_generator
from app.models.proposal import Proposal, ProposalStatus
from app.models.client import Client
from app.models.template import Template

logger = structlog.get_logger(__name__)


class AIService:
    """Orchestrates GPT-4 generation + PDF creation for proposals."""

    async def generate_and_store(self, proposal_id: str, db: AsyncSession) -> Proposal:
        """
        Full pipeline: fetch proposal → call GPT-4 → render HTML → generate PDF → store.
        Called from within a Celery task.
        """
        result = await db.execute(select(Proposal).where(Proposal.id == UUID(proposal_id)))
        proposal = result.scalar_one_or_none()
        if not proposal:
            logger.error("Proposal not found for AI generation", proposal_id=proposal_id)
            raise ValueError(f"Proposal {proposal_id} not found")

        client_result = await db.execute(select(Client).where(Client.id == proposal.client_id))
        client = client_result.scalar_one_or_none()

        template_content = None
        if proposal.template_id:
            tmpl_result = await db.execute(
                select(Template).where(Template.id == proposal.template_id)
            )
            tmpl = tmpl_result.scalar_one_or_none()
            if tmpl:
                template_content = tmpl.content
                template_content = (template_content or "").replace(
                    "{client_name}", client.company_name
                ).replace("{budget}", proposal.budget_range or "").replace(
                    "{timeline}", proposal.timeline or ""
                )

        try:
            # Call GPT-4
            ai_result = await ai_engine.generate_proposal(
                client_name=client.company_name,
                client_industry=client.industry or "Technology",
                client_description=client.description or "",
                service_type=proposal.service_type,
                budget_range=proposal.budget_range or "To be discussed",
                timeline=proposal.timeline or "To be discussed",
                tone=proposal.tone,
                language=proposal.language,
                template_content=template_content,
                custom_instructions=proposal.custom_instructions,
                brand_guidelines=client.brand_guidelines,
            )

            # Generate HTML from JSON content
            content_html = self._render_proposal_html(ai_result["sections"], client.company_name)

            # Update proposal with generated content
            proposal.content_json = ai_result["sections"]
            proposal.content_html = content_html
            proposal.tokens_used = ai_result["tokens_used"]
            proposal.model_used = ai_result["model_used"]
            proposal.status = ProposalStatus.GENERATED

            # Extract total value if pricing table exists
            investment = ai_result["sections"].get("investment", {})
            if isinstance(investment, dict) and "total" in investment:
                proposal.total_value = float(investment.get("total", 0))

            # Generate PDF
            workspace_result = await db.execute(
                select(type("Workspace", (), {})).where(True)  # Simplified
            )
            pdf_path = await pdf_generator.generate_proposal_pdf(
                proposal_id=str(proposal.id),
                proposal_data=ai_result["sections"],
                client_name=client.company_name,
                workspace_branding=None,
            )
            proposal.pdf_path = pdf_path

            # Save version snapshot
            from app.services.proposal_service import ProposalService
            service = ProposalService(db)
            await service.create_version_snapshot(
                proposal=proposal,
                change_summary="Initial AI generation",
            )
            proposal.current_version = 1

            await db.commit()
            await db.refresh(proposal)

            logger.info(
                "Proposal generation complete",
                proposal_id=proposal_id,
                tokens_used=ai_result["tokens_used"],
            )
            return proposal

        except Exception as e:
            proposal.status = ProposalStatus.DRAFT
            await db.commit()
            logger.error("Proposal generation failed", proposal_id=proposal_id, error=str(e))
            raise

    def _render_proposal_html(self, sections: dict, client_name: str) -> str:
        """Convert the JSON proposal sections to an HTML string."""
        def safe_list(items) -> str:
            if isinstance(items, list):
                return "".join(f"<li>{item}</li>" for item in items)
            return f"<li>{items}</li>"

        investment = sections.get("investment", {})
        items_html = ""
        if isinstance(investment, dict) and "items" in investment:
            rows = investment["items"]
            if isinstance(rows, list):
                items_html = "".join(
                    f"<tr><td>{r.get('item','')}</td><td>{r.get('description','')}</td>"
                    f"<td style='text-align:right'>${r.get('total', 0):,.0f}</td></tr>"
                    for r in rows
                )

        phases_html = ""
        scope = sections.get("scope_of_work", [])
        if isinstance(scope, list):
            for phase in scope:
                if isinstance(phase, dict):
                    deliverables = safe_list(phase.get("deliverables", []))
                    phases_html += f"""
                    <div class="phase">
                        <h4>{phase.get('title', '')}</h4>
                        <p>{phase.get('description', '')}</p>
                        <p><strong>Duration:</strong> {phase.get('duration', '')}</p>
                        <ul>{deliverables}</ul>
                    </div>"""

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Proposal for {client_name}</title>
<style>
  body {{ font-family: 'Inter', Arial, sans-serif; margin: 0; color: #1a1a2e; }}
  .section {{ margin: 32px 0; }}
  h2 {{ color: #4f46e5; border-bottom: 2px solid #e0e7ff; padding-bottom: 8px; }}
  h3, h4 {{ color: #374151; }}
  table {{ width: 100%; border-collapse: collapse; }}
  th, td {{ padding: 10px 12px; border: 1px solid #e5e7eb; text-align: left; }}
  th {{ background: #f3f4f6; font-weight: 600; }}
  .phase {{ background: #f9fafb; padding: 16px; border-radius: 8px; margin: 12px 0; }}
  ul {{ padding-left: 20px; }}
  li {{ margin: 6px 0; }}
</style>
</head>
<body>
<h1>Proposal for {client_name}</h1>

<div class="section">
  <h2>Executive Summary</h2>
  <p>{sections.get("executive_summary", "")}</p>
</div>

<div class="section">
  <h2>About Us</h2>
  <p>{sections.get("about_us", "")}</p>
</div>

<div class="section">
  <h2>Problem Statement</h2>
  <p>{sections.get("problem_statement", "")}</p>
</div>

<div class="section">
  <h2>Proposed Solution</h2>
  <p>{sections.get("proposed_solution", "")}</p>
</div>

<div class="section">
  <h2>Scope of Work</h2>
  {phases_html}
</div>

<div class="section">
  <h2>Key Deliverables</h2>
  <ul>{safe_list(sections.get("deliverables", []))}</ul>
</div>

<div class="section">
  <h2>Investment</h2>
  <p>{investment.get("summary", "") if isinstance(investment, dict) else ""}</p>
  <table>
    <thead><tr><th>Item</th><th>Description</th><th>Total</th></tr></thead>
    <tbody>{items_html}</tbody>
  </table>
  <p><strong>Total Investment: ${investment.get("total", 0):,.0f}</strong></p>
  <p><em>{investment.get("payment_terms", "") if isinstance(investment, dict) else ""}</em></p>
</div>

<div class="section">
  <h2>ROI Projection</h2>
  <p>{sections.get("roi_projection", "")}</p>
</div>

<div class="section">
  <h2>Why Us</h2>
  <p>{sections.get("why_us", "")}</p>
</div>

<div class="section">
  <h2>Terms and Conditions</h2>
  <p>{sections.get("terms_and_conditions", "")}</p>
</div>

<div class="section">
  <h2>Next Steps</h2>
  <p>{sections.get("next_steps", "")}</p>
  <p><strong>{sections.get("cta", "")}</strong></p>
</div>
</body>
</html>"""


ai_service = AIService()
