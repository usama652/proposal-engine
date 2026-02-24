"""
Analytics Tests
"""

import pytest
from httpx import AsyncClient
from unittest.mock import patch
import uuid


@pytest.mark.asyncio
async def test_analytics_overview_no_data(client: AsyncClient, auth_headers):
    """Analytics overview returns valid structure even with no data."""
    fake_workspace_id = str(uuid.uuid4())
    response = await client.get(
        f"/api/analytics/workspaces/{fake_workspace_id}/overview",
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert "proposals" in data
    assert "leads" in data
    assert "win_rate_percent" in data["proposals"]


@pytest.mark.asyncio
async def test_analytics_timeline(client: AsyncClient, auth_headers):
    """Timeline endpoint returns a list of date-count pairs."""
    fake_workspace_id = str(uuid.uuid4())
    response = await client.get(
        f"/api/analytics/workspaces/{fake_workspace_id}/timeline",
        params={"days": 7},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


@pytest.mark.asyncio
async def test_analytics_snapshots_empty(client: AsyncClient, auth_headers):
    """Snapshots endpoint returns empty list for workspace with no data."""
    fake_workspace_id = str(uuid.uuid4())
    response = await client.get(
        f"/api/analytics/workspaces/{fake_workspace_id}/snapshots",
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert isinstance(response.json(), list)
