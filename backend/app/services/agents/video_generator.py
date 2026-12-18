import time
from pathlib import Path
from typing import Any, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import storage_service
from app.models.media import Avatar, GeneratedVideo, Script, Voiceover
from app.models.orchestration import AgentExecutionLog
from app.services.billing_service import (
    CREDIT_RATE_CARD,
    check_resource_quota,
    commit_reserved_credits,
    increment_video_usage,
    release_reserved_credits,
    reserve_credits,
)
from app.services.ffmpeg_editor import render_storyboard_video
from app.services.providers.avatar import avatar_client
from app.services.providers.llm import llm_router
from app.services.providers.tts import tts_client
from app.services.providers.video import (
    generative_video_client,
    validate_video_provider_capabilities,
)


async def generate_script_with_agent(
    db: AsyncSession,
    *,
    tenant_id: str,
    workspace_id: str,
    title: str,
    topic_summary: str,
    target_format: str = "short_form",
    platform: str = "youtube_shorts",
    language: str = "en",
    tone: str = "engaging",
    campaign_id: Optional[str] = None,
    topic_id: Optional[str] = None,
    workflow_run_id: Optional[str] = None,
    revision_notes: str = "",
) -> Script:
    started = time.perf_counter()
    credit_cost = CREDIT_RATE_CARD["script_generation"]
    await reserve_credits(db, tenant_id, "script_generation", credit_cost, provider_name="llm", reference_id=campaign_id)
    try:
        chapter_req = (
            "Include structured chapters with timestamps." if target_format == "long_form" else "Keep pacing tight under 60 seconds."
        )
        system_prompt = (
            "You are Agent 3A (AI Scriptwriter). Produce a platform-optimized video script. "
            f"{chapter_req} Return JSON with keys: hook (string), body (string), cta (string), "
            "chapters (list of {title, start_sec, summary}), captions_and_hashtags ({caption, hashtags: []})."
        )
        user_prompt = (
            f"Title: {title}\nTopic Context: {topic_summary}\nFormat: {target_format}\n"
            f"Platform: {platform}\nLanguage: {language}\nTone: {tone}\nRevision Notes: {revision_notes}"
        )
        llm_res = await llm_router.complete_json(
            db=db, tenant_id=tenant_id, system_prompt=system_prompt, user_prompt=user_prompt
        )
        d = llm_res["data"]
        script = Script(
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            campaign_id=campaign_id,
            topic_id=topic_id,
            title=title[:300],
            target_format=target_format,
            platform=platform,
            language=language,
            tone=tone,
            hook=str(d.get("hook", "")),
            body=str(d.get("body", "")),
            cta=str(d.get("cta", "")),
            chapters=list(d.get("chapters", [])),
            captions_and_hashtags=dict(d.get("captions_and_hashtags", {})),
        )
        db.add(script)
        await commit_reserved_credits(
            db, tenant_id, credit_cost, "script_generation", provider_name=llm_res["provider"], reference_id=campaign_id
        )
        db.add(
            AgentExecutionLog(
                tenant_id=tenant_id,
                workflow_run_id=workflow_run_id,
                agent_name="ai_video_generator",
                action="generate_script",
                status="succeeded",
                duration_ms=int((time.perf_counter() - started) * 1000),
                input_summary={"platform": platform, "format": target_format},
                output_summary={"script_id": script.id},
            )
        )
        await db.commit()
        return script
    except Exception as exc:
        await release_reserved_credits(db, tenant_id, credit_cost, "script_generation", reference_id=campaign_id)
        await db.commit()
        raise


async def generate_voiceover_with_agent(
    db: AsyncSession,
    *,
    tenant_id: str,
    script: Script,
    provider: str = "elevenlabs",
    voice_id: str = "21m00Tcm4TlvDq8ikWAM",
    style: str = "natural",
    pronunciation_map: Optional[Dict[str, str]] = None,
) -> Voiceover:
    credit_cost = CREDIT_RATE_CARD["voiceover_generation"]
    await reserve_credits(db, tenant_id, "voiceover_generation", credit_cost, provider_name=provider, reference_id=script.id)
    try:
        full_text = f"{script.hook}. {script.body}. {script.cta}".strip()
        audio_bytes = await tts_client.synthesize_speech(
            db=db,
            tenant_id=tenant_id,
            provider=provider,
            text=full_text,
            voice_id=voice_id,
            language=script.language,
            pronunciation_map=pronunciation_map,
        )
        vo = Voiceover(
            tenant_id=tenant_id,
            script_id=script.id,
            provider=provider,
            voice_id=voice_id,
            language=script.language,
            style=style,
            pronunciation_map=pronunciation_map or {},
            status="completed",
            duration_seconds=max(5.0, len(full_text.split()) / 2.5),
        )
        db.add(vo)
        await db.flush()
        vo.storage_key = storage_service.save_bytes(tenant_id, "voiceovers", f"{vo.id}.mp3", audio_bytes)
        await commit_reserved_credits(db, tenant_id, credit_cost, "voiceover_generation", provider_name=provider, reference_id=vo.id)
        await db.commit()
        return vo
    except Exception:
        await release_reserved_credits(db, tenant_id, credit_cost, "voiceover_generation", reference_id=script.id)
        await db.commit()
        raise


async def generate_video_with_agent(
    db: AsyncSession,
    *,
    tenant_id: str,
    script: Script,
    video_format: str,
    aspect_ratio: str,
    target_platform: str,
    provider: str = "ffmpeg_storyboard",
    duration_seconds: float = 15.0,
    avatar: Optional[Avatar] = None,
    voiceover: Optional[Voiceover] = None,
    watermark_text: Optional[str] = None,
    workflow_run_id: Optional[str] = None,
) -> GeneratedVideo:
    """
    Agent 3B/D/E: Validates provider capability & subscription quota, then produces raw video.
    """
    started = time.perf_counter()
    await check_resource_quota(db, tenant_id, "long_form_video" if video_format == "long_form" else "short_form_video")
    validate_video_provider_capabilities(provider, video_format, aspect_ratio, duration_seconds)

    credit_action = "long_form_video_generation" if video_format == "long_form" else "short_form_video_generation"
    credit_cost = CREDIT_RATE_CARD[credit_action]
    await reserve_credits(db, tenant_id, credit_action, credit_cost, provider_name=provider, reference_id=script.id)

    try:
        video = GeneratedVideo(
            tenant_id=tenant_id,
            workspace_id=script.workspace_id,
            campaign_id=script.campaign_id,
            script_id=script.id,
            avatar_id=avatar.id if avatar else None,
            voiceover_id=voiceover.id if voiceover else None,
            video_format=video_format,
            aspect_ratio=aspect_ratio,
            target_platform=target_platform,
            provider=provider,
            duration_seconds=duration_seconds,
            status="processing",
        )
        db.add(video)
        await db.flush()

        if provider in ("heygen", "did"):
            ext_id = avatar.external_avatar_id if avatar else "default"
            job = await avatar_client.create_talking_head_job(
                db=db,
                tenant_id=tenant_id,
                provider=provider,
                external_avatar_id=ext_id,
                script_text=f"{script.hook} {script.body}",
                aspect_ratio=aspect_ratio,
                duration_seconds=duration_seconds,
            )
            video.external_job_id = job["external_job_id"]
            video.status = "external_queued"
            video.metadata_json = job
        elif provider == "runway":
            job = await generative_video_client.submit_runway_clip(
                db=db,
                tenant_id=tenant_id,
                prompt_text=f"{script.title}: {script.hook}",
                aspect_ratio=aspect_ratio,
                duration_seconds=int(duration_seconds),
            )
            video.external_job_id = job["external_job_id"]
            video.status = "external_queued"
            video.metadata_json = job
        else:
            # Real FFmpeg storyboard/audio-visual render
            out_dir = storage_service.tenant_dir(tenant_id, "raw_videos")
            out_mp4 = out_dir / f"{video.id}.mp4"
            audio_path: Optional[Path] = None
            if voiceover and voiceover.storage_key:
                audio_path = storage_service.resolve_tenant_file(tenant_id, voiceover.storage_key)
            render_meta = render_storyboard_video(
                output_mp4=out_mp4,
                title=script.title,
                hook=script.hook or script.body[:80],
                aspect_ratio=aspect_ratio,
                duration_seconds=duration_seconds,
                audio_path=audio_path,
                watermark_text=watermark_text,
            )
            video.raw_storage_key = f"tenants/{tenant_id}/raw_videos/{video.id}.mp4"
            video.status = "completed"
            video.metadata_json = render_meta

        await increment_video_usage(db, tenant_id, video_format)
        await commit_reserved_credits(db, tenant_id, credit_cost, credit_action, provider_name=provider, reference_id=video.id)
        db.add(
            AgentExecutionLog(
                tenant_id=tenant_id,
                workflow_run_id=workflow_run_id,
                agent_name="ai_video_generator",
                action="generate_video",
                status="succeeded",
                duration_ms=int((time.perf_counter() - started) * 1000),
                input_summary={"provider": provider, "format": video_format, "aspect_ratio": aspect_ratio},
                output_summary={"video_id": video.id, "status": video.status},
            )
        )
        await db.commit()
        return video
    except Exception as exc:
        await release_reserved_credits(db, tenant_id, credit_cost, credit_action, reference_id=script.id)
        await db.commit()
        raise
