"""
PDF Generator — Converts HTML proposals to PDF using WeasyPrint
"""

import os
import asyncio
from pathlib import Path
from typing import Optional
from datetime import datetime

import structlog
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.config import settings

logger = structlog.get_logger(__name__)

TEMPLATES_DIR = Path(__file__).parent.parent / "templates" / "pdf"


class PDFGenerator:
    """Generates PDF documents from proposal data using WeasyPrint + Jinja2."""

    def __init__(self):
        self.output_dir = Path(settings.PDF_OUTPUT_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._jinja_env = Environment(
            loader=FileSystemLoader(str(TEMPLATES_DIR)),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def _render_html(self, template_name: str, context: dict) -> str:
        """Render a Jinja2 HTML template with the given context."""
        template = self._jinja_env.get_template(template_name)
        return template.render(**context)

    async def generate_proposal_pdf(
        self,
        *,
        proposal_id: str,
        proposal_data: dict,
        client_name: str,
        workspace_branding: Optional[dict] = None,
    ) -> str:
        """
        Generate a proposal PDF and return the file path.
        Runs WeasyPrint in a thread executor to avoid blocking the event loop.
        """
        context = {
            "proposal": proposal_data,
            "client_name": client_name,
            "branding": workspace_branding or {},
            "generated_at": datetime.utcnow().strftime("%B %d, %Y"),
            "proposal_id": proposal_id,
        }

        html_content = self._render_html("proposal.html", context)
        output_path = self.output_dir / f"proposal_{proposal_id}.pdf"

        await asyncio.get_event_loop().run_in_executor(
            None,
            self._write_pdf,
            html_content,
            str(output_path),
        )

        logger.info("PDF generated", path=str(output_path), proposal_id=proposal_id)
        return str(output_path)

    def _write_pdf(self, html_content: str, output_path: str) -> None:
        """Synchronous WeasyPrint call (runs in thread pool)."""
        try:
            from weasyprint import HTML, CSS
            from weasyprint.text.fonts import FontConfiguration

            font_config = FontConfiguration()
            css = CSS(
                string="""
                @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
                body { font-family: 'Inter', sans-serif; }
                """,
                font_config=font_config,
            )
            HTML(string=html_content).write_pdf(
                output_path,
                stylesheets=[css],
                font_config=font_config,
            )
        except Exception as e:
            logger.error("PDF generation failed", error=str(e))
            raise

    async def generate_signature_certificate(
        self,
        *,
        proposal_id: str,
        signer_name: str,
        signer_email: str,
        signed_at: datetime,
        ip_address: str,
        signature_data: str,
    ) -> str:
        """Generate a certificate of completion PDF after signing."""
        context = {
            "proposal_id": proposal_id,
            "signer_name": signer_name,
            "signer_email": signer_email,
            "signed_at": signed_at.strftime("%B %d, %Y at %H:%M UTC"),
            "ip_address": ip_address,
            "signature_data": signature_data,
            "generated_at": datetime.utcnow().strftime("%B %d, %Y"),
        }

        html_content = self._render_html("certificate.html", context)
        output_path = self.output_dir / f"certificate_{proposal_id}.pdf"

        await asyncio.get_event_loop().run_in_executor(
            None,
            self._write_pdf,
            html_content,
            str(output_path),
        )

        logger.info("Certificate generated", path=str(output_path))
        return str(output_path)


# ── Singleton ─────────────────────────────────────────────────────────────────
pdf_generator = PDFGenerator()
