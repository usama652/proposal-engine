"""
AI Service Tests — Mock OpenAI and test proposal generation pipeline
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import json

from app.core.ai_engine import AIEngine
from app.core.prompt_builder import PromptBuilder


@pytest.mark.asyncio
async def test_prompt_builder_system_prompt_formal():
    """Formal tone produces the correct system prompt language."""
    builder = PromptBuilder()
    prompt = builder.build_system_prompt(tone="formal", language="en")
    assert "English" in prompt
    assert "formal" in prompt.lower()
    assert "json" in prompt.lower()


@pytest.mark.asyncio
async def test_prompt_builder_system_prompt_italian():
    """Italian language setting is reflected in the system prompt."""
    builder = PromptBuilder()
    prompt = builder.build_system_prompt(tone="executive", language="it")
    assert "Italian" in prompt


@pytest.mark.asyncio
async def test_prompt_builder_user_prompt_contains_client_info():
    """User prompt contains all required client fields."""
    builder = PromptBuilder()
    prompt = builder.build_user_prompt(
        client_name="Acme Corp",
        client_industry="FinTech",
        client_description="A payment processor",
        service_type="API Integration",
        budget_range="$20,000 - $40,000",
        timeline="3 months",
    )
    assert "Acme Corp" in prompt
    assert "FinTech" in prompt
    assert "API Integration" in prompt
    assert "$20,000" in prompt


@pytest.mark.asyncio
async def test_generate_proposal_calls_openai():
    """AIEngine.generate_proposal calls OpenAI with correct parameters."""
    mock_content = json.dumps({
        "executive_summary": "Test summary",
        "about_us": "About us",
        "problem_statement": "Problem",
        "proposed_solution": "Solution",
        "scope_of_work": [],
        "deliverables": ["Deliverable 1"],
        "timeline": {"total_duration": "3 months", "milestones": []},
        "investment": {"summary": "s", "items": [], "total": 30000, "payment_terms": "30 days"},
        "roi_projection": "200% ROI",
        "why_us": "Best team",
        "case_studies": [],
        "terms_and_conditions": "Standard terms",
        "next_steps": "Sign",
        "cta": "Get started",
    })

    mock_response = MagicMock()
    mock_response.choices = [MagicMock(
        message=MagicMock(content=mock_content),
        finish_reason="stop",
    )]
    mock_response.usage = MagicMock(total_tokens=1200)

    with patch("app.core.ai_engine.AsyncOpenAI") as MockOpenAI:
        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = mock_response
        MockOpenAI.return_value = mock_client

        engine = AIEngine()
        result = await engine.generate_proposal(
            client_name="TechCo",
            client_industry="Software",
            client_description="B2B software company",
            service_type="SaaS Platform",
            budget_range="$50,000 - $80,000",
            timeline="6 months",
            tone="formal",
            language="en",
        )

    assert result["tokens_used"] == 1200
    assert "executive_summary" in result["sections"]
    assert result["sections"]["executive_summary"] == "Test summary"
    mock_client.chat.completions.create.assert_called_once()


@pytest.mark.asyncio
async def test_generate_proposal_with_brand_guidelines():
    """Brand guidelines are injected into the system prompt."""
    builder = PromptBuilder()
    prompt = builder.build_system_prompt(
        tone="casual",
        language="en",
        brand_guidelines={
            "tagline": "Innovation First",
            "tone_of_voice": "Bold and direct",
            "colors": ["#FF5733", "#C70039"],
            "personality": "Disruptive",
        },
    )
    assert "Innovation First" in prompt
    assert "Bold and direct" in prompt


@pytest.mark.asyncio
async def test_improve_section():
    """improve_section returns improved text for a section."""
    improved_text = "Enhanced executive summary with better ROI focus."

    with patch("app.core.ai_engine.AsyncOpenAI") as MockOpenAI:
        mock_client = AsyncMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(
            message=MagicMock(content=improved_text)
        )]
        mock_client.chat.completions.create.return_value = mock_response
        MockOpenAI.return_value = mock_client

        engine = AIEngine()
        result = await engine.improve_section(
            section_name="executive_summary",
            current_content="Original summary",
            instruction="Focus more on ROI",
        )

    assert result == improved_text
