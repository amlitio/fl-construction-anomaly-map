from __future__ import annotations
from app.agents.llm import LLMClient

SYSTEM = """You extract structured contractor license data from messy HTML.
Return JSON with fields:
license_number, licensee_name_raw, status, expires_on (YYYY-MM-DD or null),
license_type, board_category, main_address, mailing_address, location_address,
discipline_flag (bool), discipline_summary (string or null), source_url (string or null).
If a field is not present, return null."""

async def parse_dbpr_html_with_agent(html: str, source_url: str | None = None) -> dict | None:
    client = LLMClient()
    user = f"SOURCE_URL: {source_url or ''}\n\nHTML:\n{html[:200000]}"  # hard cap to avoid runaway
    return await client.extract_json(SYSTEM, user)
