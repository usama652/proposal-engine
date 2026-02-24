"""
Lead Schemas
"""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.models.lead import LeadSource, LeadStage


class LeadCreate(BaseModel):
    workspace_id: UUID
    client_id: Optional[UUID] = None
    assigned_to: Optional[UUID] = None
    company_name: str = Field(..., min_length=1, max_length=255)
    contact_name: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    country: Optional[str] = None
    stage: LeadStage = LeadStage.NEW
    source: LeadSource = LeadSource.OTHER
    budget_range: Optional[str] = None
    estimated_value: Optional[float] = None
    currency: str = "USD"
    notes: Optional[str] = None
    tags: Optional[List[str]] = Field(default_factory=list)
    follow_up_at: Optional[datetime] = None


class LeadUpdate(BaseModel):
    company_name: Optional[str] = None
    contact_name: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    stage: Optional[LeadStage] = None
    source: Optional[LeadSource] = None
    budget_range: Optional[str] = None
    estimated_value: Optional[float] = None
    notes: Optional[str] = None
    tags: Optional[List[str]] = None
    follow_up_at: Optional[datetime] = None
    assigned_to: Optional[UUID] = None
    lost_reason: Optional[str] = None


class LeadStageUpdate(BaseModel):
    stage: LeadStage
    notes: Optional[str] = None


class LeadResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    client_id: Optional[UUID] = None
    assigned_to: Optional[UUID] = None
    company_name: str
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    country: Optional[str] = None
    stage: LeadStage
    source: LeadSource
    score: int
    budget_range: Optional[str] = None
    estimated_value: Optional[float] = None
    currency: str
    notes: Optional[str] = None
    tags: Optional[List[str]] = None
    is_archived: bool
    follow_up_at: Optional[datetime] = None
    converted_at: Optional[datetime] = None
    lost_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LeadListResponse(BaseModel):
    items: List[LeadResponse]
    total: int
    page: int
    page_size: int
