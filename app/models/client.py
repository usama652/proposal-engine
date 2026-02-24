"""
Client Model — Full client profiles with brand guidelines and contacts
"""

import uuid
from datetime import datetime
from typing import Optional, List

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # ── Company Info ──────────────────────────────────────────────────────────
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    company_size: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # ── Primary Contact ───────────────────────────────────────────────────────
    primary_contact_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    primary_contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    primary_contact_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    primary_contact_role: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # ── Brand Guidelines ──────────────────────────────────────────────────────
    brand_guidelines: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=dict)
    # Structure: {tagline, tone_of_voice, colors, fonts, logo_url, personality}

    # ── Financials ────────────────────────────────────────────────────────────
    total_contract_value: Mapped[Optional[float]] = mapped_column(Numeric(15, 2), nullable=True, default=0)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)

    # ── Metadata ──────────────────────────────────────────────────────────────
    tags: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True, default=list)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    proposals: Mapped[List["Proposal"]] = relationship("Proposal", back_populates="client")

    def __repr__(self) -> str:
        return f"<Client {self.company_name}>"
