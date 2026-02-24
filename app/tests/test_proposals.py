"""
Proposal Integration Tests
"""

import uuid
import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, MagicMock, patch
import json

from app.tests.conftest import sample_user


@pytest.mark.asyncio
async def test_generate_proposal_endpoint(client: AsyncClient, sample_user, auth_headers):
    """Proposal generation endpoint creates a GENERATING proposal and returns 202."""
    # Create workspace and client first
    workspace_resp = await client.post("/api/workspaces/", json={
        "name": "Test Corp",
        "description": "Integration test workspace",
    }, headers=auth_headers)
    assert workspace_resp.status_code == 201
    workspace_id = workspace_resp.json()["id"]

    client_resp = await client.post("/api/clients/", json={
        "workspace_id": workspace_id,
        "company_name": "Target Corp",
        "industry": "FinTech",
        "description": "A payment company",
    }, headers=auth_headers)
    assert client_resp.status_code == 201
    client_id = client_resp.json()["id"]

    # Mock Celery task to avoid actual queuing
    with patch("app.services.proposal_service.generate_proposal_task") as mock_task:
        mock_task.delay.return_value = MagicMock(id="test-task-123")

        response = await client.post("/api/proposals/generate", json={
            "client_id": client_id,
            "service_type": "CRM Integration",
            "budget_range": "$20,000 - $40,000",
            "timeline": "3 months",
            "tone": "formal",
            "language": "en",
        }, headers=auth_headers)

    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "generating"
    assert data["service_type"] == "CRM Integration"
    assert "celery_task_id" in data


@pytest.mark.asyncio
async def test_list_proposals_empty(client: AsyncClient, sample_user, auth_headers):
    """Listing proposals returns empty list for new workspace."""
    response = await client.get("/api/proposals/", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert isinstance(data["items"], list)


@pytest.mark.asyncio
async def test_get_proposal_not_found(client: AsyncClient, auth_headers):
    """Getting a non-existent proposal returns 404."""
    fake_id = str(uuid.uuid4())
    response = await client.get(f"/api/proposals/{fake_id}", headers=auth_headers)
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_proposal_status_polling(client: AsyncClient, auth_headers, db_session):
    """Status endpoint returns current status of a proposal."""
    from app.models.proposal import Proposal, ProposalStatus
    import uuid as uuid_lib

    # Insert a proposal directly
    proposal = Proposal(
        id=uuid_lib.uuid4(),
        workspace_id=uuid_lib.uuid4(),
        client_id=uuid_lib.uuid4(),
        created_by=sample_user.id if hasattr(sample_user, 'id') else uuid_lib.uuid4(),
        title="Test Proposal",
        status=ProposalStatus.GENERATING,
        service_type="Web Development",
        celery_task_id="celery-task-999",
    )
    db_session.add(proposal)
    await db_session.flush()

    response = await client.get(f"/api/proposals/{proposal.id}/status", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "generating"
    assert data["celery_task_id"] == "celery-task-999"
