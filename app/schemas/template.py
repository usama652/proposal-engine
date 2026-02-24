"""
Template Schema
"""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class TemplateCreate(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    industry: Optional[str] = None
    service_type: Optional[str] = None
    is_public: bool = False
    content: Optional[str] = None
    content_json: Optional[dict] = None
    variables: Optional[List[str]] = Field(default_factory=list)
    tags: Optional[List[str]] = Field(default_factory=list)


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    service_type: Optional[str] = None
    is_public: Optional[bool] = None
    content: Optional[str] = None
    content_json: Optional[dict] = None
    variables: Optional[List[str]] = None
    tags: Optional[List[str]] = None


class TemplateResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    name: str
    description: Optional[str] = None
    industry: Optional[str] = None
    service_type: Optional[str] = None
    is_public: bool
    is_active: bool
    variables: Optional[List[str]] = None
    usage_count: int
    win_count: int
    version: int
    tags: Optional[List[str]] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TemplateListResponse(BaseModel):
    items: List[TemplateResponse]
    total: int
    page: int
    page_size: int
