"""
Signature Schemas
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.models.signature import SignatureStatus


class SignatureCreate(BaseModel):
    signer_name: str = Field(..., min_length=1, max_length=255)
    signer_email: EmailStr
    signer_title: Optional[str] = None
    expires_in_days: int = Field(30, ge=1, le=365)


class SignatureSubmit(BaseModel):
    signer_name: str
    signer_email: EmailStr
    signer_title: Optional[str] = None
    signature_image_b64: str = Field(
        ...,
        description="Base64-encoded PNG image of the handwritten or typed signature",
    )
    agree_to_terms: bool = Field(True, description="Signer must agree to e-signature terms")


class SignatureResponse(BaseModel):
    id: UUID
    proposal_id: UUID
    signing_url: str
    status: SignatureStatus
    expires_at: datetime
    signer_name: Optional[str] = None
    signer_email: Optional[str] = None
    signer_title: Optional[str] = None
    signed_at: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    certificate_id: Optional[str] = None
    certificate_pdf_path: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SignatureStatusResponse(BaseModel):
    id: UUID
    proposal_id: UUID
    status: SignatureStatus
    expires_at: datetime
    signer_name: Optional[str] = None
    signer_email: Optional[str] = None
    opened_at: Optional[datetime] = None
    signed_at: Optional[datetime] = None
    # Proposal content for the signing page preview
    proposal_content: Optional[dict] = None

    model_config = {"from_attributes": True}
