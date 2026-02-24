"""
Analytics Model — Pre-aggregated analytics snapshots and metrics
"""

import uuid
import enum
from datetime import datetime, date
from typing import Optional

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, func, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AnalyticsPeriod(str, enum.Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class WorkspaceAnalytics(Base):
    """Daily aggregated analytics snapshot per workspace."""

    __tablename__ = "workspace_analytics"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    period: Mapped[AnalyticsPeriod] = mapped_column(
        Enum(AnalyticsPeriod), default=AnalyticsPeriod.DAILY, nullable=False
    )
    period_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # ── Proposal Metrics ──────────────────────────────────────────────────────
    proposals_generated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    proposals_sent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    proposals_signed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    proposals_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    proposals_expired: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # ── Pipeline Metrics ──────────────────────────────────────────────────────
    pipeline_value: Mapped[Optional[float]] = mapped_column(Numeric(15, 2), nullable=True)
    closed_won_value: Mapped[Optional[float]] = mapped_column(Numeric(15, 2), nullable=True)
    win_rate: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)  # percentage
    avg_time_to_sign_hours: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)

    # ── Lead Metrics ──────────────────────────────────────────────────────────
    leads_added: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    leads_converted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # ── Detailed breakdown (JSON) ──────────────────────────────────────────────
    breakdown: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # { by_service_type, by_lead_source, by_template, by_language }

    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<WorkspaceAnalytics workspace={self.workspace_id} date={self.period_date}>"
