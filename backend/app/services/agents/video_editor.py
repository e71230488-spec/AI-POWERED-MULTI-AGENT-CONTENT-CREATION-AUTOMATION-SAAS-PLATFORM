import time
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import OmniStudioError
from app.core.storage import storage_service
from app.models.media import EditedVideo, GeneratedVideo, Script, Subtitle, Thumbnail
from app.models.orchestration import AgentExecutionLog
from app.services.billing_service import (
    CREDIT_RATE_CARD,
    commit_reserved_credits,
    release_reserved_credits,
    reserve_credits,
)
from app.services.ffmpeg_editor import (
    generate_srt_from_script,
    post_process_video_with_ffmpeg,
)


async def run_automated_video_editor(
    db: AsyncSession,
    *,
    tenant_id: str,
    generated_video: GeneratedVideo,
    script: Script,
    export_platform: str = "youtube_shorts",
    aspect_ratio: str = "9:16",
    remove_silence: bool = True,
    normalize_audio: bool = True,
    watermark_text: Optional[str] = None,
    workflow_run_id: Optional[str] = None,
) -> EditedVideo:
    """
    Agent 4: Runs real FFmpeg post-production preserving raw source and generating
    platform-ready MP4, SRT subtitles, and thumbnail.
    """
    started = time.perf_counter()
    if not generated_video.raw_storage_key:
        raise OmniStudioError(
            "Generated video has no local raw file yet (external avatar render may still be queued).",
            code="raw_video_unavailable",
        )

    credit_cost = CREDIT_RATE_CARD["ffmpeg_post_production"]
    await reserve_credits(
        db, tenant_id, "ffmpeg_post_production", credit_cost, provider_name="ffmpeg", reference_id=generated_video.id
    )

    try:
        input_path = storage_service.resolve_tenant_file(tenant_id, generated_video.raw_storage_key)
        edited = EditedVideo(
            tenant_id=tenant_id,
            generated_video_id=generated_video.id,
            campaign_id=generated_video.campaign_id,
            export_platform=export_platform,
            aspect_ratio=aspect_ratio,
            duration_seconds=generated_video.duration_seconds,
            status="processing",
        )
        db.add(edited)
        await db.flush()

        out_dir = storage_service.tenant_dir(tenant_id, "edited_videos")
        out_mp4 = out_dir / f"{edited.id}.mp4"
        thumb_dir = storage_service.tenant_dir(tenant_id, "thumbnails")
        thumb_jpg = thumb_dir / f"{edited.id}.jpg"

        report = post_process_video_with_ffmpeg(
            input_mp4=input_path,
            output_mp4=out_mp4,
            thumbnail_jpg=thumb_jpg,
            aspect_ratio=aspect_ratio,
            remove_silence=remove_silence,
            normalize_audio=normalize_audio,
            watermark_text=watermark_text,
        )

        edited.edited_storage_key = f"tenants/{tenant_id}/edited_videos/{edited.id}.mp4"
        edited.resolution = report["resolution"]
        edited.file_size_bytes = report["file_size_bytes"]
        edited.editing_operations = report["operations_applied"]
        edited.quality_report = report["quality_report"]
        edited.status = "ready_for_approval"

        if report["thumbnail_generated"]:
            w, h = (1080, 1920) if aspect_ratio == "9:16" else (1920, 1080)
            db.add(
                Thumbnail(
                    tenant_id=tenant_id,
                    edited_video_id=edited.id,
                    storage_key=f"tenants/{tenant_id}/thumbnails/{edited.id}.jpg",
                    width=w,
                    height=h,
                )
            )

        srt_text = generate_srt_from_script(f"{script.hook}. {script.body}. {script.cta}", generated_video.duration_seconds)
        srt_key = storage_service.save_bytes(tenant_id, "subtitles", f"{edited.id}.srt", srt_text.encode("utf-8"))
        db.add(
            Subtitle(
                tenant_id=tenant_id,
                edited_video_id=edited.id,
                language=script.language,
                format="srt",
                content_text=srt_text,
                storage_key=srt_key,
            )
        )

        await commit_reserved_credits(
            db, tenant_id, credit_cost, "ffmpeg_post_production", provider_name="ffmpeg", reference_id=edited.id
        )
        db.add(
            AgentExecutionLog(
                tenant_id=tenant_id,
                workflow_run_id=workflow_run_id,
                agent_name="automated_video_editor",
                action="post_process_video",
                status="succeeded",
                duration_ms=int((time.perf_counter() - started) * 1000),
                input_summary={"generated_video_id": generated_video.id, "aspect_ratio": aspect_ratio},
                output_summary={"edited_video_id": edited.id, "bytes": edited.file_size_bytes},
            )
        )
        await db.commit()
        return edited
    except Exception as exc:
        await release_reserved_credits(
            db, tenant_id, credit_cost, "ffmpeg_post_production", reference_id=generated_video.id
        )
        await db.commit()
        raise
