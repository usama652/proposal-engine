"""
Proposal Model — Core entity for AI-generated proposals
"""

import uuid
import enum
from datetime import datetime
from typing import Optional, List

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, func, JSON, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ProposalStatus(str, enum.Enum):
    DRAFT = "draft"
    GENERATING = "generating"
    GENERATED = "generated"
    SENT = "sent"
    VIEWED = "viewed"
    SIGNED = "signed"
    EXPIRED = "expired"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class ProposalTone(str, enum.Enum):
    FORMAL = "formal"
    CASUAL = "casual"
    TECHNICAL = "technical"
    EXECUTIVE = "executive"


class ProposalLanguage(str, enum.Enum):
    EN = "en"
    IT = "it"
    ES = "es"
    FR = "fr"
    DE = "de"


class Proposal(Base):
    __tablename__ = "proposals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lead_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("leads.id", ondelete="SET NULL"), nullable=True
    )
    template_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("templates.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # ── Title & Status ────────────────────────────────────────────────────────
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[ProposalStatus] = mapped_column(
        Enum(ProposalStatus), default=ProposalStatus.DRAFT, nullable=False, index=True
    )
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # ── Generation Parameters ─────────────────────────────────────────────────
    service_type: Mapped[str] = mapped_column(String(255), nullable=False)
    budget_range: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    timeline: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tone: Mapped[ProposalTone] = mapped_column(
        Enum(ProposalTone), default=ProposalTone.FORMAL, nullable=False
    )
    language: Mapped[ProposalLanguage] = mapped_column(
        Enum(ProposalLanguage), default=ProposalLanguage.EN, nullable=False
    )
    custom_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ── Generated Content ─────────────────────────────────────────────────────
    content_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    content_html: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pdf_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tokens_used: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    model_used: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # ── Value ─────────────────────────────────────────────────────────────────
    total_value: Mapped[Optional[float]] = mapped_column(Numeric(15, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)

    # ── Celery Task ───────────────────────────────────────────────────────────
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # ── Engagement Tracking ───────────────────────────────────────────────────
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    first_viewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_viewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    client: Mapped["Client"] = relationship("Client", back_populates="proposals")
    versions: Mapped[List["ProposalVersion"]] = relationship(
        "ProposalVersion", back_populates="proposal", cascade="all, delete-orphan"
    )
    signature: Mapped[Optional["Signature"]] = relationship(
        "Signature", back_populates="proposal", uselist=False
    )

    def __repr__(self) -> str:
        return f"<Proposal {self.title} [{self.status}]>"
