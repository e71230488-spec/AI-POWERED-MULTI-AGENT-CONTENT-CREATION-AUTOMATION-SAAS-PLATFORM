from dataclasses import dataclass
from typing import Dict, List, Optional
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProviderCapabilityError, ProviderConfigurationError
from app.services.providers.credentials import resolve_provider_api_key


@dataclass(frozen=True)
class VideoProviderCapabilities:
    provider: str
    supported_formats: List[str]
    supported_aspect_ratios: List[str]
    max_duration_seconds: int
    requires_external_api_key: bool


VIDEO_PROVIDER_CAPABILITIES: Dict[str, VideoProviderCapabilities] = {
    "heygen": VideoProviderCapabilities(
        provider="heygen",
        supported_formats=["short_form", "long_form"],
        supported_aspect_ratios=["9:16", "16:9"],
        max_duration_seconds=300,
        requires_external_api_key=True,
    ),
    "did": VideoProviderCapabilities(
        provider="did",
        supported_formats=["short_form", "long_form"],
        supported_aspect_ratios=["9:16", "16:9"],
        max_duration_seconds=180,
        requires_external_api_key=True,
    ),
    "runway": VideoProviderCapabilities(
        provider="runway",
        supported_formats=["short_form"],
        supported_aspect_ratios=["9:16", "16:9"],
        max_duration_seconds=10,
        requires_external_api_key=True,
    ),
    "ffmpeg_storyboard": VideoProviderCapabilities(
        provider="ffmpeg_storyboard",
        supported_formats=["short_form", "long_form"],
        supported_aspect_ratios=["9:16", "16:9"],
        max_duration_seconds=1800,
        requires_external_api_key=False,
    ),
}


def validate_video_provider_capabilities(
    provider: str,
    video_format: str,
    aspect_ratio: str,
    duration_seconds: float,
) -> VideoProviderCapabilities:
    caps = VIDEO_PROVIDER_CAPABILITIES.get(provider)
    if not caps:
        raise ProviderCapabilityError(provider, f"Unknown video provider '{provider}'.")
    if video_format not in caps.supported_formats:
        raise ProviderCapabilityError(
            provider,
            f"Provider '{provider}' does not support format '{video_format}'. Supported: {caps.supported_formats}",
        )
    if aspect_ratio not in caps.supported_aspect_ratios:
        raise ProviderCapabilityError(
            provider,
            f"Provider '{provider}' does not support aspect ratio '{aspect_ratio}'.",
        )
    if duration_seconds > caps.max_duration_seconds:
        raise ProviderCapabilityError(
            provider,
            f"Requested duration {duration_seconds}s exceeds '{provider}' maximum of {caps.max_duration_seconds}s.",
        )
    return caps


class GenerativeVideoClient:
    """Integrates Runway Gen-3 API with strict capability validation."""

    async def submit_runway_clip(
        self,
        *,
        db: Optional[AsyncSession],
        tenant_id: str,
        prompt_text: str,
        aspect_ratio: str,
        duration_seconds: int = 5,
    ) -> Dict[str, str]:
        validate_video_provider_capabilities("runway", "short_form", aspect_ratio, duration_seconds)
        api_key = await resolve_provider_api_key(db, tenant_id, "runway")
        if not api_key:
            raise ProviderConfigurationError(
                "runway",
                "Runway API key is not configured.",
                "Set RUNWAY_API_KEY in Organization Settings -> AI Credentials.",
            )
        ratio = "768:1280" if aspect_ratio == "9:16" else "1280:768"
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                "https://api.dev.runwayml.com/v1/image_to_video",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "X-Runway-Version": "2024-11-06",
                },
                json={
                    "model": "gen3a_turbo",
                    "promptText": prompt_text[:500],
                    "ratio": ratio,
                    "duration": min(10, max(5, duration_seconds)),
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return {"provider": "runway", "external_job_id": data.get("id", ""), "status": "queued"}


generative_video_client = GenerativeVideoClient()
