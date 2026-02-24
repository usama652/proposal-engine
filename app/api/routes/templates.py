"""
Templates Routes — Proposal template CRUD with variable system
"""

import structlog
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select, func
from uuid import UUID

from app.api.deps import CurrentUser, DBSession, Pagination
from app.models.template import Template
from app.schemas.template import TemplateCreate, TemplateResponse, TemplateUpdate, TemplateListResponse

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.post("/", response_model=TemplateResponse, status_code=201, summary="Create a template")
async def create_template(payload: TemplateCreate, current_user: CurrentUser, db: DBSession):
    """
    Create a reusable proposal template.
    Use {client_name}, {budget}, {timeline} as variable placeholders.
    """
    template = Template(**payload.model_dump(), created_by=current_user.id)
    db.add(template)
    await db.flush()
    await db.refresh(template)
    logger.info("Template created", template_id=str(template.id), name=template.name)
    return template


@router.get("/", response_model=TemplateListResponse, summary="List templates")
async def list_templates(
    workspace_id: UUID,
    current_user: CurrentUser,
    db: DBSession,
    pagination: Pagination,
    industry: str = None,
    service_type: str = None,
):
    query = select(Template).where(
        Template.workspace_id == workspace_id, Template.is_active == True
    )
    if industry:
        query = query.where(Template.industry == industry)
    if service_type:
        query = query.where(Template.service_type.ilike(f"%{service_type}%"))

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar()

    query = query.order_by(Template.usage_count.desc()).offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(query)
    templates = result.scalars().all()

    return TemplateListResponse(items=templates, total=total, page=pagination.page, page_size=pagination.page_size)


@router.get("/{template_id}", response_model=TemplateResponse, summary="Get a template")
async def get_template(template_id: UUID, current_user: CurrentUser, db: DBSession):
    result = await db.execute(select(Template).where(Template.id == template_id))
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found.")
    return template


@router.put("/{template_id}", response_model=TemplateResponse, summary="Update a template")
async def update_template(
    template_id: UUID, payload: TemplateUpdate, current_user: CurrentUser, db: DBSession
):
    result = await db.execute(select(Template).where(Template.id == template_id))
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(template, field, value)
    template.version += 1
    await db.flush()
    await db.refresh(template)
    return template


@router.post("/{template_id}/duplicate", response_model=TemplateResponse, status_code=201, summary="Duplicate a template")
async def duplicate_template(template_id: UUID, new_name: str, current_user: CurrentUser, db: DBSession):
    """Create a copy of an existing template with a new name."""
    result = await db.execute(select(Template).where(Template.id == template_id))
    original = result.scalar_one_or_none()
    if not original:
        raise HTTPException(status_code=404, detail="Template not found.")

    duplicate = Template(
        workspace_id=original.workspace_id,
        name=new_name,
        description=original.description,
        industry=original.industry,
        service_type=original.service_type,
        content=original.content,
        content_json=original.content_json,
        variables=original.variables,
        created_by=current_user.id,
    )
    db.add(duplicate)
    await db.flush()
    await db.refresh(duplicate)
    return duplicate


@router.delete("/{template_id}", status_code=204, summary="Delete a template")
async def delete_template(template_id: UUID, current_user: CurrentUser, db: DBSession):
    result = await db.execute(select(Template).where(Template.id == template_id))
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found.")
    template.is_active = False  # Soft delete
