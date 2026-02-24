"""
Prompt Builder — Constructs GPT-4 system and user prompts for proposal generation
"""

from typing import Optional

LANGUAGE_MAP = {
    "en": "English",
    "it": "Italian",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
}

TONE_INSTRUCTIONS = {
    "formal": "Use formal, professional business language. Avoid contractions and casual expressions.",
    "casual": "Use friendly, conversational language. Approachable but still professional.",
    "technical": "Use precise technical terminology. Include details about methodologies and technologies.",
    "executive": "Write for C-suite executives. Focus on ROI, strategic value, and business outcomes. Be concise.",
}


class PromptBuilder:
    """Builds structured prompts for the AI proposal generation pipeline."""

    def build_system_prompt(
        self,
        *,
        tone: str = "formal",
        language: str = "en",
        brand_guidelines: Optional[dict] = None,
    ) -> str:
        lang_name = LANGUAGE_MAP.get(language, "English")
        tone_instruction = TONE_INSTRUCTIONS.get(tone, TONE_INSTRUCTIONS["formal"])
        brand_section = ""

        if brand_guidelines:
            brand_section = f"""
## Client Brand Guidelines
- Company tagline: {brand_guidelines.get('tagline', 'N/A')}
- Tone of voice: {brand_guidelines.get('tone_of_voice', 'Professional')}
- Key colors: {brand_guidelines.get('colors', 'N/A')}
- Brand personality: {brand_guidelines.get('personality', 'N/A')}
Incorporate these brand elements subtly where appropriate.
"""

        return f"""You are an expert B2B sales proposal writer with 15+ years of experience winning enterprise deals.
You create compelling, data-driven proposals that convert prospects into clients.

## Language
Write the ENTIRE proposal in {lang_name}. All sections, headings, and content must be in {lang_name}.

## Tone
{tone_instruction}
{brand_section}
## Output Format
You MUST return a valid JSON object with EXACTLY these keys:
{{
  "executive_summary": "string",
  "about_us": "string",
  "problem_statement": "string",
  "proposed_solution": "string",
  "scope_of_work": [
    {{"phase": "Phase 1", "title": "string", "description": "string", "duration": "string", "deliverables": ["string"]}}
  ],
  "deliverables": ["string"],
  "timeline": {{
    "total_duration": "string",
    "milestones": [
      {{"milestone": "string", "description": "string", "date_offset": "string"}}
    ]
  }},
  "investment": {{
    "summary": "string",
    "items": [
      {{"item": "string", "description": "string", "quantity": 1, "unit_price": 0, "total": 0}}
    ],
    "subtotal": 0,
    "discount": 0,
    "total": 0,
    "payment_terms": "string"
  }},
  "roi_projection": "string",
  "why_us": "string",
  "case_studies": ["string"],
  "terms_and_conditions": "string",
  "next_steps": "string",
  "cta": "string"
}}

Make every section compelling, specific, and tailored to the client's needs. Use real numbers where possible."""

    def build_user_prompt(
        self,
        *,
        client_name: str,
        client_industry: str,
        client_description: str,
        service_type: str,
        budget_range: str,
        timeline: str,
        template_content: Optional[str] = None,
        custom_instructions: Optional[str] = None,
    ) -> str:
        template_section = ""
        if template_content:
            template_section = f"\n## Reference Template Structure\n{template_content}\n"

        custom_section = ""
        if custom_instructions:
            custom_section = f"\n## Special Instructions from Sales Rep\n{custom_instructions}\n"

        return f"""Generate a complete, winning business proposal for the following client:

## Client Details
- **Company Name:** {client_name}
- **Industry:** {client_industry}
- **About the Client:** {client_description}

## Engagement Details
- **Service Type:** {service_type}
- **Budget Range:** {budget_range}
- **Desired Timeline:** {timeline}
{template_section}{custom_section}
Create a persuasive, tailored proposal that addresses this client's specific pain points and positions our solution as the ideal choice. Make the investment section detailed with line items that justify the budget range provided. The ROI projection should include specific percentages and timeframes."""
