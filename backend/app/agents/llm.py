from __future__ import annotations
import os
import httpx
from app.core.config import settings

class LLMClient:
    def __init__(self):
        self.provider = (settings.llm_provider or "none").lower()

    async def extract_json(self, system: str, user: str) -> dict | None:
        """Best-effort JSON extraction via an LLM. Returns None if disabled or misconfigured."""
        if self.provider != "openai":
            return None
        if not settings.openai_api_key:
            return None

        url = settings.openai_base_url.rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
        payload = {
            "model": settings.openai_model,
            "temperature": 0,
            "response_format": {"type":"json_object"},
            "messages": [
                {"role":"system","content": system},
                {"role":"user","content": user},
            ],
        }
        async with httpx.AsyncClient(timeout=45) as client:
            r = await client.post(url, headers=headers, json=payload)
            if r.status_code >= 400:
                return None
            data = r.json()
            try:
                return data["choices"][0]["message"]["content"] and __import__("json").loads(data["choices"][0]["message"]["content"])
            except:
                return None
