"""
E-Signature Engine — Generates signing tokens, certificates, and manages signing workflow
"""

import base64
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional
import secrets

import structlog

from app.core.security import generate_signing_token
from app.config import settings

logger = structlog.get_logger(__name__)


class SignatureEngine:
    """Handles e-signature token generation, verification, and certificate data."""

    def generate_signing_link(
        self,
        *,
        proposal_id: str,
        client_email: str,
        expires_in_days: int = 30,
    ) -> dict:
        """
        Generate a unique, expiring signing link for a proposal.
        Returns token, expiry, and the full signing URL.
        """
        token = generate_signing_token()
        expires_at = datetime.now(timezone.utc) + timedelta(days=expires_in_days)

        signing_url = f"{settings.APP_URL}/sign/{token}"

        logger.info(
            "Signing link generated",
            proposal_id=proposal_id,
            client_email=client_email,
            expires_at=expires_at.isoformat(),
        )

        return {
            "token": token,
            "signing_url": signing_url,
            "expires_at": expires_at,
        }

    def build_certificate_data(
        self,
        *,
        proposal_id: str,
        signer_name: str,
        signer_email: str,
        signed_at: datetime,
        ip_address: str,
        user_agent: str,
        signature_image_b64: str,
    ) -> dict:
        """
        Build the certificate data dict for storing and PDF generation.
        Includes a tamper-evident hash of the signing event.
        """
        # Create a tamper-evident fingerprint
        fingerprint_source = (
            f"{proposal_id}:{signer_email}:{signed_at.isoformat()}:{ip_address}"
        )
        fingerprint = hashlib.sha256(fingerprint_source.encode()).hexdigest()

        return {
            "proposal_id": proposal_id,
            "signer_name": signer_name,
            "signer_email": signer_email,
            "signed_at": signed_at,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "signature_image_b64": signature_image_b64,
            "certificate_id": f"CERT-{secrets.token_hex(8).upper()}",
            "integrity_hash": fingerprint,
        }

    def validate_signature_image(self, signature_b64: str) -> bool:
        """
        Validate that the provided base64 string is a valid PNG image.
        Rejects empty or malformed signatures.
        """
        try:
            if not signature_b64 or len(signature_b64) < 100:
                return False
            decoded = base64.b64decode(signature_b64)
            # PNG magic bytes: \x89PNG\r\n\x1a\n
            return decoded[:8] == b"\x89PNG\r\n\x1a\n"
        except Exception:
            return False

    def is_token_expired(self, expires_at: datetime) -> bool:
        """Check if a signing token has expired."""
        now = datetime.now(timezone.utc)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        return now > expires_at


# ── Singleton ─────────────────────────────────────────────────────────────────
signature_engine = SignatureEngine()
