"""
Client Schemas
"""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class BrandGuidelines(BaseModel):
    tagline: Optional[str] = None
    tone_of_voice: Optional[str] = None
    colors: Optional[List[str]] = None
    fonts: Optional[List[str]] = None
    logo_url: Optional[str] = None
    personality: Optional[str] = None


class ClientCreate(BaseModel):
    workspace_id: UUID
    company_name: str = Field(..., min_length=1, max_length=255)
    industry: Optional[str] = None
    company_size: Optional[str] = None
    website: Optional[str] = None
    description: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    primary_contact_name: Optional[str] = None
    primary_contact_email: Optional[EmailStr] = None
    primary_contact_phone: Optional[str] = None
    primary_contact_role: Optional[str] = None
    brand_guidelines: Optional[BrandGuidelines] = None
    notes: Optional[str] = None
    tags: Optional[List[str]] = Field(default_factory=list)
    currency: str = "USD"


class ClientUpdate(BaseModel):
    company_name: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    website: Optional[str] = None
    description: Optional[str] = None
    primary_contact_name: Optional[str] = None
    primary_contact_email: Optional[EmailStr] = None
    primary_contact_phone: Optional[str] = None
    brand_guidelines: Optional[BrandGuidelines] = None
    notes: Optional[str] = None
    tags: Optional[List[str]] = None


class ClientResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    company_name: str
    industry: Optional[str] = None
    company_size: Optional[str] = None
    website: Optional[str] = None
    description: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    primary_contact_name: Optional[str] = None
    primary_contact_email: Optional[str] = None
    primary_contact_phone: Optional[str] = None
    primary_contact_role: Optional[str] = None
    brand_guidelines: Optional[dict] = None
    total_contract_value: Optional[float] = None
    currency: str
    tags: Optional[List[str]] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ClientListResponse(BaseModel):
    items: List[ClientResponse]
    total: int
    page: int
    page_size: int
