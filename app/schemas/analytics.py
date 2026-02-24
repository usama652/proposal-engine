"""
Analytics Schemas
"""

from datetime import date, datetime
from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel

from app.models.analytics import AnalyticsPeriod


class AnalyticsSnapshotResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    period: AnalyticsPeriod
    period_date: date
    proposals_generated: int
    proposals_sent: int
    proposals_signed: int
    proposals_rejected: int
    proposals_expired: int
    pipeline_value: Optional[float] = None
    closed_won_value: Optional[float] = None
    win_rate: Optional[float] = None
    avg_time_to_sign_hours: Optional[float] = None
    leads_added: int
    leads_converted: int
    breakdown: Optional[dict] = None
    computed_at: datetime

    model_config = {"from_attributes": True}


class ProposalTimelinePoint(BaseModel):
    date: str
    count: int


class AnalyticsOverviewResponse(BaseModel):
    workspace_id: str
    period_days: int
    proposals: Dict
    leads: Dict
