from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.storage import storage_service
from app.core.tenant import TenantContext, require_permission
from app.models.media import Avatar, EditedVideo, GeneratedVideo, Script, Subtitle, Thumbnail, Voiceover
from app.models.workspace import Workspace
from app.schemas import (
    CustomAvatarCreate,
    ScriptGenerateRequest,
    VideoEditRequest,
    VideoGenerateRequest,
    VoiceoverGenerateRequest,
)
from app.services.agents.video_editor import run_automated_video_editor
from app.services.agents.video_generator import (
    generate_script_with_agent,
    generate_video_with_agent,
    generate_voiceover_with_agent,
)
from app.services.providers.avatar import avatar_client
from app.services.providers.video import VIDEO_PROVIDER_CAPABILITIES

router = APIRouter(tags=["AI Studio & Video Production"])


@router.get("/scripts")
async def list_scripts(
    ctx: TenantContext = Depends(require_permission("video:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(Script).where(Script.tenant_id == ctx.tenant_id).order_by(Script.created_at.desc()))
    ).scalars().all()
    return [
        {
            "id": s.id,
            "title": s.title,
            "target_format": s.target_format,
            "platform": s.platform,
            "language": s.language,
            "tone": s.tone,
            "hook": s.hook,
            "body": s.body,
            "cta": s.cta,
            "chapters": s.chapters,
            "captions_and_hashtags": s.captions_and_hashtags,
            "created_at": s.created_at,
        }
        for s in rows
    ]


@router.post("/scripts/generate", status_code=status.HTTP_201_CREATED)
async def generate_script(
    payload: ScriptGenerateRequest,
    ctx: TenantContext = Depends(require_permission("agent:run")),
    db: AsyncSession = Depends(get_db),
):
    ws = (
        await db.execute(
            select(Workspace).where(Workspace.id == payload.workspace_id, Workspace.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not ws:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Workspace not found"})

    s = await generate_script_with_agent(
        db,
        tenant_id=ctx.tenant_id,
        workspace_id=ws.id,
        title=payload.title,
        topic_summary=payload.topic_summary,
        target_format=payload.target_format,
        platform=payload.platform,
        language=payload.language,
        tone=payload.tone,
        campaign_id=payload.campaign_id,
        topic_id=payload.topic_id,
        revision_notes=payload.revision_notes,
    )
    return {
        "id": s.id,
        "title": s.title,
        "hook": s.hook,
        "body": s.body,
        "cta": s.cta,
        "chapters": s.chapters,
        "captions_and_hashtags": s.captions_and_hashtags,
    }


@router.get("/avatars")
async def list_avatars(
    ctx: TenantContext = Depends(require_permission("video:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(Avatar).where(Avatar.tenant_id == ctx.tenant_id))).scalars().all()
    return [
        {
            "id": a.id,
            "name": a.name,
            "provider": a.provider,
            "external_avatar_id": a.external_avatar_id,
            "style": a.style,
            "is_custom": a.is_custom,
            "is_authorized": a.is_authorized,
        }
        for a in rows
    ]


@router.get("/avatars/provider/{provider}")
async def list_remote_provider_avatars(
    provider: str,
    ctx: TenantContext = Depends(require_permission("video:read")),
    db: AsyncSession = Depends(get_db),
):
    items = await avatar_client.list_remote_avatars(db=db, tenant_id=ctx.tenant_id, provider=provider)
    return {"provider": provider, "avatars": items}


@router.post("/avatars/custom", status_code=status.HTTP_201_CREATED)
async def create_custom_avatar(
    payload: CustomAvatarCreate,
    ctx: TenantContext = Depends(require_permission("video:write")),
    db: AsyncSession = Depends(get_db),
):
    if not payload.is_authorized:
        raise HTTPException(
            status_code=400,
            detail={"code": "authorization_required", "message": "Custom avatar creation requires explicit authorization confirmation"},
        )
    avatar = Avatar(
        tenant_id=ctx.tenant_id,
        name=payload.name,
        provider=payload.provider,
        external_avatar_id=payload.external_avatar_id,
        style=payload.style,
        preview_url=payload.preview_url,
        is_custom=True,
        is_authorized=payload.is_authorized,
    )
    db.add(avatar)
    await db.commit()
    return {"id": avatar.id, "name": avatar.name, "provider": avatar.provider, "is_custom": True}


@router.get("/voiceovers")
async def list_voiceovers(
    ctx: TenantContext = Depends(require_permission("video:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(Voiceover).where(Voiceover.tenant_id == ctx.tenant_id))).scalars().all()
    return [
        {
            "id": v.id,
            "script_id": v.script_id,
            "provider": v.provider,
            "voice_id": v.voice_id,
            "language": v.language,
            "duration_seconds": v.duration_seconds,
            "status": v.status,
            "storage_key": v.storage_key,
        }
        for v in rows
    ]


@router.post("/voiceovers/generate", status_code=status.HTTP_201_CREATED)
async def generate_voiceover(
    payload: VoiceoverGenerateRequest,
    ctx: TenantContext = Depends(require_permission("agent:run")),
    db: AsyncSession = Depends(get_db),
):
    script = (
        await db.execute(select(Script).where(Script.id == payload.script_id, Script.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    if not script:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Script not found"})
    vo = await generate_voiceover_with_agent(
        db,
        tenant_id=ctx.tenant_id,
        script=script,
        provider=payload.provider,
        voice_id=payload.voice_id,
        style=payload.style,
        pronunciation_map=payload.pronunciation_map,
    )
    return {"id": vo.id, "status": vo.status, "storage_key": vo.storage_key, "duration_seconds": vo.duration_seconds}


@router.get("/videos/providers/capabilities")
async def get_provider_capabilities(ctx: TenantContext = Depends(require_permission("video:read"))):
    return {
        k: {
            "provider": v.provider,
            "supported_formats": v.supported_formats,
            "supported_aspect_ratios": v.supported_aspect_ratios,
            "max_duration_seconds": v.max_duration_seconds,
            "requires_external_api_key": v.requires_external_api_key,
        }
        for k, v in VIDEO_PROVIDER_CAPABILITIES.items()
    }


@router.get("/videos")
async def list_generated_videos(
    ctx: TenantContext = Depends(require_permission("video:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(GeneratedVideo)
            .where(GeneratedVideo.tenant_id == ctx.tenant_id)
            .order_by(GeneratedVideo.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": v.id,
            "script_id": v.script_id,
            "video_format": v.video_format,
            "aspect_ratio": v.aspect_ratio,
            "target_platform": v.target_platform,
            "provider": v.provider,
            "duration_seconds": v.duration_seconds,
            "raw_storage_key": v.raw_storage_key,
            "status": v.status,
            "created_at": v.created_at,
        }
        for v in rows
    ]


@router.post("/videos/generate", status_code=status.HTTP_201_CREATED)
async def generate_video(
    payload: VideoGenerateRequest,
    ctx: TenantContext = Depends(require_permission("agent:run")),
    db: AsyncSession = Depends(get_db),
):
    script = (
        await db.execute(select(Script).where(Script.id == payload.script_id, Script.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    if not script:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Script not found"})

    avatar = None
    if payload.avatar_id:
        avatar = (
            await db.execute(select(Avatar).where(Avatar.id == payload.avatar_id, Avatar.tenant_id == ctx.tenant_id))
        ).scalar_one_or_none()
    voiceover = None
    if payload.voiceover_id:
        voiceover = (
            await db.execute(
                select(Voiceover).where(Voiceover.id == payload.voiceover_id, Voiceover.tenant_id == ctx.tenant_id)
            )
        ).scalar_one_or_none()

    gv = await generate_video_with_agent(
        db,
        tenant_id=ctx.tenant_id,
        script=script,
        video_format=payload.video_format,
        aspect_ratio=payload.aspect_ratio,
        target_platform=payload.target_platform,
        provider=payload.provider,
        duration_seconds=payload.duration_seconds,
        avatar=avatar,
        voiceover=voiceover,
        watermark_text=payload.watermark_text,
    )
    return {
        "id": gv.id,
        "status": gv.status,
        "provider": gv.provider,
        "video_format": gv.video_format,
        "aspect_ratio": gv.aspect_ratio,
        "raw_storage_key": gv.raw_storage_key,
        "external_job_id": gv.external_job_id,
    }


@router.post("/videos/{video_id}/edit", status_code=status.HTTP_201_CREATED)
async def edit_video(
    video_id: str,
    payload: VideoEditRequest,
    ctx: TenantContext = Depends(require_permission("video:write")),
    db: AsyncSession = Depends(get_db),
):
    gv = (
        await db.execute(
            select(GeneratedVideo).where(GeneratedVideo.id == video_id, GeneratedVideo.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not gv:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Generated video not found"})
    script = (
        await db.execute(select(Script).where(Script.id == gv.script_id, Script.tenant_id == ctx.tenant_id))
    ).scalar_one()

    edited = await run_automated_video_editor(
        db,
        tenant_id=ctx.tenant_id,
        generated_video=gv,
        script=script,
        export_platform=payload.export_platform,
        aspect_ratio=payload.aspect_ratio,
        remove_silence=payload.remove_silence,
        normalize_audio=payload.normalize_audio,
        watermark_text=payload.watermark_text,
    )
    return {
        "id": edited.id,
        "generated_video_id": edited.generated_video_id,
        "export_platform": edited.export_platform,
        "aspect_ratio": edited.aspect_ratio,
        "resolution": edited.resolution,
        "file_size_bytes": edited.file_size_bytes,
        "edited_storage_key": edited.edited_storage_key,
        "quality_report": edited.quality_report,
        "status": edited.status,
    }


@router.get("/videos/edited")
async def list_edited_videos(
    ctx: TenantContext = Depends(require_permission("video:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(EditedVideo).where(EditedVideo.tenant_id == ctx.tenant_id).order_by(EditedVideo.created_at.desc())
        )
    ).scalars().all()
    out = []
    for ev in rows:
        thumb = (
            await db.execute(
                select(Thumbnail).where(Thumbnail.edited_video_id == ev.id, Thumbnail.tenant_id == ctx.tenant_id)
            )
        ).scalar_one_or_none()
        sub = (
            await db.execute(
                select(Subtitle).where(Subtitle.edited_video_id == ev.id, Subtitle.tenant_id == ctx.tenant_id)
            )
        ).scalar_one_or_none()
        out.append(
            {
                "id": ev.id,
                "generated_video_id": ev.generated_video_id,
                "export_platform": ev.export_platform,
                "aspect_ratio": ev.aspect_ratio,
                "resolution": ev.resolution,
                "file_size_bytes": ev.file_size_bytes,
                "edited_storage_key": ev.edited_storage_key,
                "thumbnail_key": thumb.storage_key if thumb else None,
                "subtitle_key": sub.storage_key if sub else None,
                "quality_report": ev.quality_report,
                "status": ev.status,
                "created_at": ev.created_at,
            }
        )
    return out


@router.get("/media/download")
async def download_tenant_media(
    key: str = Query(..., description="Tenant-scoped relative storage key"),
    ctx: TenantContext = Depends(require_permission("video:read")),
):
    path = storage_service.resolve_tenant_file(ctx.tenant_id, key)
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail={"code": "file_not_found", "message": "Media file not found"})
    return FileResponse(path)
