import json
from typing import Any, Dict, Optional
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProviderConfigurationError
from app.services.providers.credentials import resolve_provider_api_key


class LLMProviderRouter:
    """Real multi-provider LLM client (OpenAI, Anthropic, Google Gemini) with JSON mode."""

    SUPPORTED_PROVIDERS = ("openai", "anthropic", "gemini")

    async def complete_json(
        self,
        *,
        db: Optional[AsyncSession],
        tenant_id: str,
        system_prompt: str,
        user_prompt: str,
        preferred_provider: Optional[str] = None,
        temperature: float = 0.4,
    ) -> Dict[str, Any]:
        providers_to_try = (
            [preferred_provider]
            if preferred_provider in self.SUPPORTED_PROVIDERS
            else list(self.SUPPORTED_PROVIDERS)
        )

        last_err: Optional[Exception] = None
        for provider in providers_to_try:
            api_key = await resolve_provider_api_key(db, tenant_id, provider)
            if not api_key:
                continue
            try:
                if provider == "openai":
                    return await self._call_openai(api_key, system_prompt, user_prompt, temperature)
                if provider == "anthropic":
                    return await self._call_anthropic(api_key, system_prompt, user_prompt, temperature)
                if provider == "gemini":
                    return await self._call_gemini(api_key, system_prompt, user_prompt, temperature)
            except Exception as exc:
                last_err = exc

        if last_err is not None:
            raise ProviderConfigurationError(
                "llm",
                f"LLM provider request failed: {last_err}",
                "Verify your OpenAI, Anthropic, or Gemini API key and billing quota.",
            )
        raise ProviderConfigurationError(
            "llm",
            "No LLM API key configured for this tenant or platform.",
            "Configure OPENAI_API_KEY, ANTHROPIC_API_KEY, or GEMINI_API_KEY in Organization Settings -> AI Credentials or environment variables.",
        )

    async def _call_openai(
        self, api_key: str, system_prompt: str, user_prompt: str, temperature: float
    ) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "temperature": temperature,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            return {"provider": "openai", "data": json.loads(content), "usage": data.get("usage", {})}

    async def _call_anthropic(
        self, api_key: str, system_prompt: str, user_prompt: str, temperature: float
    ) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": "claude-3-5-sonnet-latest",
                    "max_tokens": 4096,
                    "temperature": temperature,
                    "system": f"{system_prompt}\nReturn valid JSON only.",
                    "messages": [{"role": "user", "content": user_prompt}],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["content"][0]["text"]
            return {"provider": "anthropic", "data": _extract_json(text), "usage": data.get("usage", {})}

    async def _call_gemini(
        self, api_key: str, system_prompt: str, user_prompt: str, temperature: float
    ) -> Dict[str, Any]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "temperature": temperature,
                        "responseMimeType": "application/json",
                    },
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return {"provider": "gemini", "data": _extract_json(text), "usage": data.get("usageMetadata", {})}


def _extract_json(raw: str) -> Dict[str, Any]:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
    return json.loads(cleaned)


llm_router = LLMProviderRouter()
