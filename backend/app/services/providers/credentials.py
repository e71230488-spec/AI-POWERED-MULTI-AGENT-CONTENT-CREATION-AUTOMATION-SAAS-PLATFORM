from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.models.tenant import AIProviderCredential


async def resolve_provider_api_key(
    db: Optional[AsyncSession],
    tenant_id: str,
    provider_name: str,
) -> str:
    """
    Resolves API key with tenant BYOK preference, falling back to platform configuration.
    Never exposes decrypted values outside server-side execution.
    """
    if db is not None and tenant_id:
        res = await db.execute(
            select(AIProviderCredential).where(
                AIProviderCredential.tenant_id == tenant_id,
                AIProviderCredential.provider_name == provider_name,
                AIProviderCredential.is_active.is_(True),
            )
        )
        cred = res.scalar_one_or_none()
        if cred and cred.encrypted_api_key:
            return decrypt_secret(cred.encrypted_api_key, tenant_id)

    settings = get_settings()
    env_map = {
        "openai": settings.OPENAI_API_KEY,
        "anthropic": settings.ANTHROPIC_API_KEY,
        "gemini": settings.GEMINI_API_KEY,
        "tavily": settings.TAVILY_API_KEY,
        "serper": settings.SERPER_API_KEY,
        "youtube": settings.YOUTUBE_API_KEY,
        "elevenlabs": settings.ELEVENLABS_API_KEY,
        "heygen": settings.HEYGEN_API_KEY,
        "did": settings.DID_API_KEY,
        "runway": settings.RUNWAY_API_KEY,
    }
    return env_map.get(provider_name, "")
