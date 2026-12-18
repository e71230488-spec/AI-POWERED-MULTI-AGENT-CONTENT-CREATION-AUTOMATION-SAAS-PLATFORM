from typing import Dict, Optional
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProviderConfigurationError
from app.services.providers.credentials import resolve_provider_api_key


class TTSProviderClient:
    """Real Text-to-Speech synthesis via ElevenLabs or OpenAI Audio Speech API."""

    async def synthesize_speech(
        self,
        *,
        db: Optional[AsyncSession],
        tenant_id: str,
        provider: str,
        text: str,
        voice_id: str,
        language: str = "en",
        pronunciation_map: Optional[Dict[str, str]] = None,
    ) -> bytes:
        processed_text = text
        for term, phonetic in (pronunciation_map or {}).items():
            processed_text = processed_text.replace(term, phonetic)

        if provider == "elevenlabs":
            api_key = await resolve_provider_api_key(db, tenant_id, "elevenlabs")
            if not api_key:
                raise ProviderConfigurationError(
                    "elevenlabs",
                    "ElevenLabs API key is not configured.",
                    "Set ELEVENLABS_API_KEY in Organization Settings -> AI Credentials or environment variables.",
                )
            selected_voice = voice_id or "21m00Tcm4TlvDq8ikWAM"
            async with httpx.AsyncClient(timeout=90.0) as client:
                resp = await client.post(
                    f"https://api.elevenlabs.io/v1/text-to-speech/{selected_voice}",
                    headers={"xi-api-key": api_key, "Accept": "audio/mpeg"},
                    json={
                        "text": processed_text,
                        "model_id": "eleven_multilingual_v2",
                        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
                    },
                )
                resp.raise_for_status()
                return resp.content

        if provider == "openai_tts":
            api_key = await resolve_provider_api_key(db, tenant_id, "openai")
            if not api_key:
                raise ProviderConfigurationError(
                    "openai_tts",
                    "OpenAI API key is not configured for OpenAI TTS.",
                    "Set OPENAI_API_KEY in Organization Settings -> AI Credentials.",
                )
            async with httpx.AsyncClient(timeout=90.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/audio/speech",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": "gpt-4o-mini-tts",
                        "voice": voice_id or "alloy",
                        "input": processed_text,
                        "response_format": "mp3",
                    },
                )
                resp.raise_for_status()
                return resp.content

        raise ProviderConfigurationError(
            provider,
            f"Unsupported TTS provider '{provider}'.",
            "Use 'elevenlabs' or 'openai_tts'.",
        )


tts_client = TTSProviderClient()
