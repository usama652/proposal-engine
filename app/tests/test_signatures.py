"""
Signature Tests — E-signature workflow, token generation, and certificate creation
"""

import uuid
import base64
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock

import pytest

from app.core.signature_engine import SignatureEngine
from app.core.security import generate_signing_token, sign_webhook_payload, verify_webhook_signature


def test_generate_signing_link():
    """Signing link contains token, URL, and expiry."""
    engine = SignatureEngine()
    result = engine.generate_signing_link(
        proposal_id="abc123",
        client_email="client@company.com",
        expires_in_days=30,
    )
    assert "token" in result
    assert "signing_url" in result
    assert "expires_at" in result
    assert len(result["token"]) > 20
    assert "sign/" in result["signing_url"]


def test_signing_token_not_expired():
    """Token with future expiry is not expired."""
    engine = SignatureEngine()
    future = datetime.now(timezone.utc) + timedelta(days=10)
    assert not engine.is_token_expired(future)


def test_signing_token_expired():
    """Token with past expiry is expired."""
    engine = SignatureEngine()
    past = datetime.now(timezone.utc) - timedelta(days=1)
    assert engine.is_token_expired(past)


def test_validate_signature_image_valid_png():
    """Valid base64-encoded PNG image passes validation."""
    engine = SignatureEngine()
    # Create a minimal PNG (1x1 pixel)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDAT"
        b"\x08\xd7c\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N"
        b"\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    encoded = base64.b64encode(png_bytes).decode()
    assert engine.validate_signature_image(encoded)


def test_validate_signature_image_invalid():
    """Non-PNG or empty base64 fails validation."""
    engine = SignatureEngine()
    assert not engine.validate_signature_image("")
    assert not engine.validate_signature_image("abc")
    assert not engine.validate_signature_image(base64.b64encode(b"not a png at all").decode())


def test_build_certificate_data():
    """Certificate data contains all required fields and a non-empty integrity hash."""
    engine = SignatureEngine()
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
    sig_b64 = base64.b64encode(png_bytes).decode()

    cert = engine.build_certificate_data(
        proposal_id="proposal-001",
        signer_name="John Doe",
        signer_email="john@doe.com",
        signed_at=datetime.now(timezone.utc),
        ip_address="192.168.1.1",
        user_agent="Mozilla/5.0",
        signature_image_b64=sig_b64,
    )

    assert cert["certificate_id"].startswith("CERT-")
    assert len(cert["integrity_hash"]) == 64
    assert cert["signer_name"] == "John Doe"
    assert cert["ip_address"] == "192.168.1.1"


def test_webhook_signature_verification():
    """Webhook HMAC signature round-trip works correctly."""
    payload = b'{"event": "signature.completed", "proposal_id": "abc"}'
    signature = sign_webhook_payload(payload)
    assert signature.startswith("sha256=")
    assert verify_webhook_signature(payload, signature)


def test_webhook_signature_tampered():
    """Tampered payload fails verification."""
    payload = b'{"event": "signature.completed"}'
    signature = sign_webhook_payload(payload)
    tampered = b'{"event": "hacked"}'
    assert not verify_webhook_signature(tampered, signature)
