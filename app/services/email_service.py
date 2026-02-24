"""
Email Service — Async email sending with Jinja2 templates
"""

from typing import Optional
import structlog
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from app.config import settings

logger = structlog.get_logger(__name__)


class EmailService:
    """Async SMTP email sender."""

    async def send_email(
        self,
        *,
        to_email: str,
        to_name: str,
        subject: str,
        html_body: str,
        text_body: Optional[str] = None,
    ) -> bool:
        """Send an HTML email asynchronously via SMTP."""
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
        msg["To"] = f"{to_name} <{to_email}>"

        if text_body:
            msg.attach(MIMEText(text_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        try:
            await aiosmtplib.send(
                msg,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USER,
                password=settings.SMTP_PASSWORD,
                start_tls=settings.SMTP_TLS,
            )
            logger.info("Email sent", to=to_email, subject=subject)
            return True
        except Exception as e:
            logger.error("Email send failed", to=to_email, error=str(e))
            return False

    async def send_proposal_link_email(
        self,
        *,
        to_email: str,
        to_name: str,
        proposer_name: str,
        proposal_title: str,
        signing_url: str,
        expires_at: str,
    ) -> bool:
        """Send the signing link email to a client."""
        html = f"""
        <div style="font-family: Inter, sans-serif; max-width: 600px; margin: 0 auto; padding: 32px; background: #f9fafb; border-radius: 12px;">
            <h2 style="color: #111827; margin-bottom: 8px;">You've received a proposal</h2>
            <p style="color: #6b7280;">Hi {to_name},</p>
            <p style="color: #374151;">{proposer_name} has sent you a proposal: <strong>{proposal_title}</strong></p>
            <p style="color: #374151;">Click below to review and sign:</p>
            <a href="{signing_url}" 
               style="display: inline-block; background: #4f46e5; color: white; padding: 12px 24px; border-radius: 8px; text-decoration: none; font-weight: 600; margin: 16px 0;">
               Review & Sign Proposal
            </a>
            <p style="color: #9ca3af; font-size: 14px;">This link expires on {expires_at}. If you have questions, reply to this email.</p>
        </div>
        """
        return await self.send_email(
            to_email=to_email,
            to_name=to_name,
            subject=f"Proposal Ready for Your Review: {proposal_title}",
            html_body=html,
        )

    async def send_signature_confirmation(
        self,
        *,
        to_email: str,
        to_name: str,
        proposal_title: str,
        certificate_id: str,
        signed_at: str,
    ) -> bool:
        """Send a confirmation email after signing."""
        html = f"""
        <div style="font-family: Inter, sans-serif; max-width: 600px; margin: 0 auto; padding: 32px; background: #f0fdf4; border-radius: 12px;">
            <h2 style="color: #166534;">✅ Proposal Signed Successfully</h2>
            <p style="color: #374151;">Hi {to_name},</p>
            <p style="color: #374151;">Thank you for signing <strong>{proposal_title}</strong>.</p>
            <p style="color: #374151;"><strong>Certificate ID:</strong> {certificate_id}</p>
            <p style="color: #374151;"><strong>Signed at:</strong> {signed_at}</p>
            <p style="color: #6b7280; font-size: 14px;">A copy of your signed agreement and certificate of completion will be sent shortly.</p>
        </div>
        """
        return await self.send_email(
            to_email=to_email,
            to_name=to_name,
            subject=f"Proposal Signed: {proposal_title}",
            html_body=html,
        )


email_service = EmailService()
