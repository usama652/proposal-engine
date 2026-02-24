"""
Test Configuration and Fixtures
Using pytest-asyncio with an in-memory SQLite database for isolated tests
"""

import asyncio
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch
import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import app
from app.config import settings
from app.models.user import User
from app.core.security import create_access_token, hash_password


# ── Test Database ─────────────────────────────────────────────────────────────
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="session")
def event_loop():
    """Create an event loop for the test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_database():
    """Create all tables in the test database before tests run."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture()
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a test database session, rolling back after each test."""
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture()
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """HTTP test client with overridden DB dependency."""
    app.dependency_overrides[get_db] = lambda: db_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# ── Test Data Fixtures ────────────────────────────────────────────────────────
@pytest_asyncio.fixture()
async def sample_user(db_session: AsyncSession) -> User:
    """Create a test user."""
    user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        full_name="Test User",
        hashed_password=hash_password("TestPass123!"),
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture()
def auth_headers(sample_user: User) -> dict:
    """Generate auth headers for the sample user."""
    token = create_access_token(str(sample_user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def mock_openai():
    """Mock the OpenAI API client to avoid real API calls in tests."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock(
        message=MagicMock(
            content='{"executive_summary": "Test summary", "about_us": "About us text", '
                    '"problem_statement": "Problem", "proposed_solution": "Solution", '
                    '"scope_of_work": [], "deliverables": ["Deliverable 1"], '
                    '"timeline": {"total_duration": "3 months", "milestones": []}, '
                    '"investment": {"summary": "Summary", "items": [], "total": 50000, '
                    '"payment_terms": "Net 30"}, "roi_projection": "200% ROI in 12 months", '
                    '"why_us": "Why us", "case_studies": [], '
                    '"terms_and_conditions": "Terms", "next_steps": "Next steps", '
                    '"cta": "Sign today"}'
        ),
        finish_reason="stop",
    )]
    mock_response.usage = MagicMock(total_tokens=1500)

    with patch("app.core.ai_engine.AsyncOpenAI") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_client_class.return_value = mock_client
        yield mock_client
