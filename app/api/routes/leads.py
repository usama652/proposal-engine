"""
Leads Routes — Pipeline management, scoring, bulk import
"""

import io
import csv
from typing import List
import structlog
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from sqlalchemy import select, func
from uuid import UUID

from app.api.deps import CurrentUser, DBSession, Pagination
from app.models.lead import Lead, LeadStage, LeadSource
from app.schemas.lead import LeadCreate, LeadResponse, LeadUpdate, LeadListResponse, LeadStageUpdate

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.post("/", response_model=LeadResponse, status_code=201, summary="Create a new lead")
async def create_lead(payload: LeadCreate, current_user: CurrentUser, db: DBSession):
    """
    Add a new lead to the pipeline.
    Lead score is automatically computed based on company size, industry, and budget.
    """
    lead = Lead(**payload.model_dump())
    lead.score = _compute_lead_score(lead)
    db.add(lead)
    await db.flush()
    await db.refresh(lead)
    logger.info("Lead created", lead_id=str(lead.id), company=lead.company_name)
    return lead


@router.get("/", response_model=LeadListResponse, summary="List leads")
async def list_leads(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
    pagination: Pagination,
    stage: LeadStage = None,
    source: LeadSource = None,
    search: str = None,
    assigned_to: UUID = None,
):
    """
    Paginated lead list with filtering by stage, source, and assignee.
    Supports full-text search on company name and contact.
    """
    query = select(Lead).where(Lead.workspace_id == workspace_id, Lead.is_archived == False)
    if stage:
        query = query.where(Lead.stage == stage)
    if source:
        query = query.where(Lead.source == source)
    if assigned_to:
        query = query.where(Lead.assigned_to == assigned_to)
    if search:
        query = query.where(
            Lead.company_name.ilike(f"%{search}%") | Lead.contact_name.ilike(f"%{search}%")
        )

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar()

    query = query.order_by(Lead.score.desc(), Lead.created_at.desc()).offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    leads = result.scalars().all()

    return LeadListResponse(items=leads, total=total, page=pagination.page, page_size=pagination.page_size)


@router.get("/{lead_id}", response_model=LeadResponse, summary="Get a lead")
async def get_lead(lead_id: UUID, current_user: CurrentUser, db: DBSession):
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return lead


@router.put("/{lead_id}", response_model=LeadResponse, summary="Update a lead")
async def update_lead(lead_id: UUID, payload: LeadUpdate, current_user: CurrentUser, db: DBSession):
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(lead, field, value)
    lead.score = _compute_lead_score(lead)
    await db.flush()
    await db.refresh(lead)
    return lead


@router.patch("/{lead_id}/stage", response_model=LeadResponse, summary="Move lead to a new stage")
async def update_lead_stage(
    lead_id: UUID, payload: LeadStageUpdate, current_user: CurrentUser, db: DBSession
):
    """Move a lead to a different pipeline stage. Logs the stage transition."""
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")

    old_stage = lead.stage
    lead.stage = payload.stage
    if payload.notes:
        lead.notes = (lead.notes or "") + f"\n[Stage changed: {old_stage} → {payload.stage}] {payload.notes}"

    await db.flush()
    await db.refresh(lead)
    logger.info("Lead stage changed", lead_id=str(lead_id), old=old_stage, new=payload.stage)
    return lead


@router.post("/bulk-import", summary="Bulk import leads via CSV")
async def bulk_import_leads(
    workspace_id: UUID,
    file: UploadFile,
    current_user: CurrentUser,
    db: DBSession,
):
    """
    Import multiple leads from a CSV file.
    Expected columns: company_name, contact_name, contact_email, industry, source, budget_range
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted.")

    content = await file.read()
    reader = csv.DictReader(io.StringIO(content.decode("utf-8")))

    imported, errors = 0, []
    for i, row in enumerate(reader, start=2):
        try:
            lead = Lead(
                workspace_id=workspace_id,
                company_name=row.get("company_name", "Unknown"),
                contact_name=row.get("contact_name"),
                contact_email=row.get("contact_email"),
                industry=row.get("industry"),
                source=row.get("source", LeadSource.OTHER),
                budget_range=row.get("budget_range"),
            )
            lead.score = _compute_lead_score(lead)
            db.add(lead)
            imported += 1
        except Exception as e:
            errors.append({"row": i, "error": str(e)})

    await db.flush()
    logger.info("Bulk import completed", imported=imported, errors=len(errors))
    return {"imported": imported, "errors": errors}


@router.delete("/{lead_id}", status_code=204, summary="Delete a lead")
async def delete_lead(lead_id: UUID, current_user: CurrentUser, db: DBSession):
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    await db.delete(lead)


def _compute_lead_score(lead: Lead) -> int:
    """Heuristic lead scoring: 0-100 based on size, industry, budget."""
    score = 0
    size_scores = {
        "1-10": 5, "11-50": 15, "51-200": 25,
        "201-500": 35, "501-1000": 45, "1000+": 60,
    }
    score += size_scores.get(lead.company_size or "", 10)
    if lead.budget_range and any(c in lead.budget_range for c in ["$", "€"]):
        score += 20
    if lead.contact_email:
        score += 10
    if lead.contact_phone:
        score += 5
    return min(score, 100)
