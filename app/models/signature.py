"""
Signature Model — E-signature workflow state and audit trail
"""

import uuid
import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text, func, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class SignatureStatus(str, enum.Enum):
    PENDING = "pending"          # Link sent, not yet opened
    OPENED = "opened"            # Client opened the signing page
    SIGNED = "signed"            # Successfully signed
    EXPIRED = "expired"          # Link expired before signing
    DECLINED = "declined"        # Client declined to sign


class Signature(Base):
    __tablename__ = "signatures"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    proposal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False, unique=True
    )

    # ── Signing Link ──────────────────────────────────────────────────────────
    signing_token: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    signing_url: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[SignatureStatus] = mapped_column(
        Enum(SignatureStatus), default=SignatureStatus.PENDING, nullable=False, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # ── Signer Info ───────────────────────────────────────────────────────────
    signer_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    signer_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    signer_title: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # ── Signing Event ─────────────────────────────────────────────────────────
    ip_address: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    signature_image_b64: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    signed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    opened_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # ── Certificate ───────────────────────────────────────────────────────────
    certificate_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    certificate_pdf_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    integrity_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # ── Metadata ──────────────────────────────────────────────────────────────
    decline_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    proposal: Mapped["Proposal"] = relationship("Proposal", back_populates="signature")

    def __repr__(self) -> str:
        return f"<Signature proposal={self.proposal_id} status={self.status}>"
