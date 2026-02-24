"""
AI Engine — GPT-4 powered proposal generation with structured output
"""

import json
import asyncio
from typing import Optional

import structlog
from openai import AsyncOpenAI

from app.config import settings
from app.core.prompt_builder import PromptBuilder

logger = structlog.get_logger(__name__)


class AIEngine:
    """Async wrapper around OpenAI GPT-4 for proposal generation."""

    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_MODEL
        self.prompt_builder = PromptBuilder()

    async def generate_proposal(
        self,
        *,
        client_name: str,
        client_industry: str,
        client_description: str,
        service_type: str,
        budget_range: str,
        timeline: str,
        tone: str = "formal",
        language: str = "en",
        template_content: Optional[str] = None,
        custom_instructions: Optional[str] = None,
        brand_guidelines: Optional[dict] = None,
    ) -> dict:
        """
        Generate a full AI proposal and return structured JSON.
        Raises on OpenAI errors.
        """
        system_prompt = self.prompt_builder.build_system_prompt(
            tone=tone,
            language=language,
            brand_guidelines=brand_guidelines,
        )
        user_prompt = self.prompt_builder.build_user_prompt(
            client_name=client_name,
            client_industry=client_industry,
            client_description=client_description,
            service_type=service_type,
            budget_range=budget_range,
            timeline=timeline,
            template_content=template_content,
            custom_instructions=custom_instructions,
        )

        logger.info(
            "Generating proposal via GPT-4",
            client=client_name,
            service=service_type,
            tone=tone,
            language=language,
        )

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=settings.OPENAI_MAX_TOKENS,
            temperature=settings.OPENAI_TEMPERATURE,
            response_format={"type": "json_object"},
        )

        raw_content = response.choices[0].message.content
        proposal_data = json.loads(raw_content)

        logger.info(
            "Proposal generated successfully",
            tokens_used=response.usage.total_tokens,
            client=client_name,
        )

        return {
            "sections": proposal_data,
            "tokens_used": response.usage.total_tokens,
            "model_used": self.model,
            "finish_reason": response.choices[0].finish_reason,
        }

    async def improve_section(
        self,
        section_name: str,
        current_content: str,
        instruction: str,
        tone: str = "formal",
    ) -> str:
        """Rewrite a single proposal section based on user instruction."""
        prompt = (
            f"You are an expert proposal writer. Improve the following '{section_name}' section "
            f"of a business proposal.\n\n"
            f"Tone: {tone}\n\n"
            f"Current content:\n{current_content}\n\n"
            f"Instruction: {instruction}\n\n"
            f"Return only the improved section text, no JSON, no extra explanation."
        )

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1024,
            temperature=0.6,
        )

        return response.choices[0].message.content.strip()

    async def translate_proposal(self, proposal_json: dict, target_language: str) -> dict:
        """Translate an existing proposal to a target language."""
        prompt = (
            f"Translate the following JSON proposal to {target_language}. "
            "Keep the JSON structure intact. Return only the translated JSON.\n\n"
            f"{json.dumps(proposal_json, ensure_ascii=False)}"
        )

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=settings.OPENAI_MAX_TOKENS,
            temperature=0.3,
            response_format={"type": "json_object"},
        )

        return json.loads(response.choices[0].message.content)


# ── Singleton ─────────────────────────────────────────────────────────────────
ai_engine = AIEngine()
