"""
Proposal Schemas — Request/response models for proposal lifecycle
"""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.proposal import ProposalLanguage, ProposalStatus, ProposalTone


class ProposalGenerateRequest(BaseModel):
    client_id: UUID
    lead_id: Optional[UUID] = None
    template_id: Optional[UUID] = None
    service_type: str = Field(..., min_length=3, max_length=255, examples=["Web Application Development"])
    budget_range: Optional[str] = Field(None, examples=["$20,000 - $50,000"])
    timeline: Optional[str] = Field(None, examples=["3-6 months"])
    tone: ProposalTone = ProposalTone.FORMAL
    language: ProposalLanguage = ProposalLanguage.EN
    custom_instructions: Optional[str] = Field(None, max_length=2000)

    model_config = {
        "json_schema_extra": {
            "example": {
                "client_id": "550e8400-e29b-41d4-a716-446655440000",
                "service_type": "Custom CRM Development",
                "budget_range": "$30,000 - $60,000",
                "timeline": "4-6 months",
                "tone": "executive",
                "language": "en",
                "custom_instructions": "Focus on integration with Salesforce and HubSpot",
            }
        }
    }


class ProposalCreateRequest(BaseModel):
    workspace_id: UUID
    client_id: UUID
    title: str
    service_type: str


class ProposalSummary(BaseModel):
    id: UUID
    title: str
    status: ProposalStatus
    service_type: str
    tone: ProposalTone
    language: ProposalLanguage
    total_value: Optional[float] = None
    currency: str
    view_count: int
    current_version: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProposalResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    client_id: UUID
    lead_id: Optional[UUID] = None
    template_id: Optional[UUID] = None
    title: str
    status: ProposalStatus
    current_version: int
    service_type: str
    budget_range: Optional[str] = None
    timeline: Optional[str] = None
    tone: ProposalTone
    language: ProposalLanguage
    custom_instructions: Optional[str] = None
    content_json: Optional[dict] = None
    content_html: Optional[str] = None
    pdf_path: Optional[str] = None
    tokens_used: Optional[int] = None
    model_used: Optional[str] = None
    total_value: Optional[float] = None
    currency: str
    celery_task_id: Optional[str] = None
    view_count: int
    first_viewed_at: Optional[datetime] = None
    last_viewed_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProposalVersionResponse(BaseModel):
    id: UUID
    proposal_id: UUID
    version_number: int
    change_summary: Optional[str] = None
    tokens_used: Optional[int] = None
    model_used: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ProposalListResponse(BaseModel):
    items: List[ProposalSummary]
    total: int
    page: int
    page_size: int
