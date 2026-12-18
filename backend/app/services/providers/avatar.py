from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProviderCapabilityError, ProviderConfigurationError
from app.services.providers.credentials import resolve_provider_api_key


AVATAR_CAPABILITIES: Dict[str, Dict[str, Any]] = {
    "heygen": {
        "aspect_ratios": ["9:16", "16:9", "1:1"],
        "max_duration_seconds": 300,
        "supports_lip_sync": True,
        "requires_paid_api": True,
    },
    "did": {
        "aspect_ratios": ["16:9", "9:16", "1:1"],
        "max_duration_seconds": 180,
        "supports_lip_sync": True,
        "requires_paid_api": True,
    },
}


class AvatarProviderClient:
    """Real HeyGen v2 and D-ID talking-head avatar clients with capability validation."""

    async def list_remote_avatars(self, *, db: Optional[AsyncSession], tenant_id: str, provider: str) -> List[Dict[str, Any]]:
        if provider == "heygen":
            api_key = await resolve_provider_api_key(db, tenant_id, "heygen")
            if not api_key:
                raise ProviderConfigurationError(
                    "heygen",
                    "HeyGen API key is required to list or render HeyGen avatars.",
                    "Configure HEYGEN_API_KEY (requires HeyGen API plan) in Organization Settings -> AI Credentials.",
                )
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(
                    "https://api.heygen.com/v2/avatars",
                    headers={"X-Api-Key": api_key},
                )
                resp.raise_for_status()
                return resp.json().get("data", {}).get("avatars", [])[:30]

        if provider == "did":
            api_key = await resolve_provider_api_key(db, tenant_id, "did")
            if not api_key:
                raise ProviderConfigurationError(
                    "did",
                    "D-ID API key is required to list or render D-ID presenters.",
                    "Configure DID_API_KEY in Organization Settings -> AI Credentials.",
                )
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(
                    "https://api.d-id.com/clips/presenters",
                    headers={"Authorization": f"Basic {api_key}"},
                )
                resp.raise_for_status()
                return resp.json().get("presenters", [])[:30]

        raise ProviderConfigurationError(provider, f"Unknown avatar provider '{provider}'.")

    async def create_talking_head_job(
        self,
        *,
        db: Optional[AsyncSession],
        tenant_id: str,
        provider: str,
        external_avatar_id: str,
        script_text: str,
        aspect_ratio: str,
        duration_seconds: float,
    ) -> Dict[str, Any]:
        caps = AVATAR_CAPABILITIES.get(provider)
        if not caps:
            raise ProviderCapabilityError(provider, f"Unsupported avatar provider '{provider}'.")
        if aspect_ratio not in caps["aspect_ratios"]:
            raise ProviderCapabilityError(provider, f"Aspect ratio '{aspect_ratio}' is not supported.")
        if duration_seconds > caps["max_duration_seconds"]:
            raise ProviderCapabilityError(
                provider,
                f"Duration {duration_seconds}s exceeds {provider} max limit of {caps['max_duration_seconds']}s.",
            )

        if provider == "heygen":
            api_key = await resolve_provider_api_key(db, tenant_id, "heygen")
            if not api_key:
                raise ProviderConfigurationError(
                    "heygen",
                    "HeyGen API key not configured.",
                    "Add HEYGEN_API_KEY in Organization Settings -> AI Credentials.",
                )
            dim = {"width": 1080, "height": 1920} if aspect_ratio == "9:16" else {"width": 1920, "height": 1080}
            async with httpx.AsyncClient(timeout=45.0) as client:
                resp = await client.post(
                    "https://api.heygen.com/v2/video/generate",
                    headers={"X-Api-Key": api_key, "Content-Type": "application/json"},
                    json={
                        "video_inputs": [
                            {
                                "character": {
                                    "type": "avatar",
                                    "avatar_id": external_avatar_id,
                                    "avatar_style": "normal",
                                },
                                "voice": {
                                    "type": "text",
                                    "input_text": script_text[:1500],
                                },
                            }
                        ],
                        "dimension": dim,
                    },
                )
                resp.raise_for_status()
                data = resp.json().get("data", {})
                return {"provider": "heygen", "external_job_id": data.get("video_id", ""), "status": "queued"}

        if provider == "did":
            api_key = await resolve_provider_api_key(db, tenant_id, "did")
            if not api_key:
                raise ProviderConfigurationError(
                    "did",
                    "D-ID API key not configured.",
                    "Add DID_API_KEY in Organization Settings -> AI Credentials.",
                )
            async with httpx.AsyncClient(timeout=45.0) as client:
                resp = await client.post(
                    "https://api.d-id.com/talks",
                    headers={"Authorization": f"Basic {api_key}", "Content-Type": "application/json"},
                    json={
                        "source_url": external_avatar_id,
                        "script": {"type": "text", "input": script_text[:1500]},
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                return {"provider": "did", "external_job_id": data.get("id", ""), "status": "queued"}

        raise ProviderCapabilityError(provider, "Unhandled provider")


avatar_client = AvatarProviderClient()
