import hashlib
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ApprovalRequiredError, ProviderConfigurationError
from app.core.security import decrypt_secret
from app.core.storage import storage_service
from app.models.media import EditedVideo
from app.models.publishing import (
    ApprovalRequest,
    PublishingHistory,
    PublishingSchedule,
    SocialMediaAccount,
)
from app.services.audit_service import create_notification
from app.services.providers.social import social_client


async def create_approval_request(
    db: AsyncSession,
    *,
    tenant_id: str,
    edited_video: EditedVideo,
    requested_by_user_id: str,
    target_platforms: List[str],
    caption_preview: str,
    hashtags_preview: List[str],
) -> ApprovalRequest:
    req = ApprovalRequest(
        tenant_id=tenant_id,
        edited_video_id=edited_video.id,
        campaign_id=edited_video.campaign_id,
        requested_by_user_id=requested_by_user_id,
        target_platforms=target_platforms,
        caption_preview=caption_preview,
        hashtags_preview=hashtags_preview,
        status="pending",
        history_log=[
            {
                "event": "created",
                "by": requested_by_user_id,
                "at": datetime.now(timezone.utc).isoformat(),
            }
        ],
    )
    db.add(req)
    await create_notification(
        db,
        tenant_id=tenant_id,
        title="Video Ready for Human Approval",
        message=f"Edited video {edited_video.id[:8]} awaits review before publishing to {', '.join(target_platforms)}.",
        category="approval",
        link_url="/dashboard/approvals",
    )
    await db.commit()
    return req


async def decide_approval(
    db: AsyncSession,
    *,
    tenant_id: str,
    approval: ApprovalRequest,
    reviewer_user_id: str,
    decision: str,  # approved, rejected, edit_requested, regeneration_requested
    notes: str = "",
) -> ApprovalRequest:
    approval.status = decision
    approval.reviewed_by_user_id = reviewer_user_id
    approval.reviewer_notes = notes
    approval.decided_at = datetime.now(timezone.utc)
    log = list(approval.history_log or [])
    log.append(
        {
            "event": decision,
            "by": reviewer_user_id,
            "notes": notes,
            "at": approval.decided_at.isoformat(),
        }
    )
    approval.history_log = log

    ev_res = await db.execute(
        select(EditedVideo).where(EditedVideo.id == approval.edited_video_id, EditedVideo.tenant_id == tenant_id)
    )
    edited_video = ev_res.scalar_one_or_none()
    if edited_video:
        edited_video.status = "approved" if decision == "approved" else decision

    await db.commit()
    return approval


def compute_publish_idempotency_key(
    tenant_id: str,
    edited_video_id: str,
    social_account_id: Optional[str],
    platform: str,
    slot_iso: str,
) -> str:
    raw = f"{tenant_id}:{edited_video_id}:{social_account_id or 'manual'}:{platform}:{slot_iso}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def schedule_and_maybe_publish(
    db: AsyncSession,
    *,
    tenant_id: str,
    edited_video: EditedVideo,
    approval: ApprovalRequest,
    platform: str,
    publish_mode: str,  # immediate, scheduled, manual_handoff
    title: str,
    caption: str,
    hashtags: List[str],
    social_account: Optional[SocialMediaAccount] = None,
    scheduled_for: Optional[datetime] = None,
    platform_settings: Optional[Dict[str, Any]] = None,
) -> PublishingSchedule:
    """
    Agent 5: Hard-enforces human approval before scheduling or publishing.
    Prevents duplicate publishing with deterministic idempotency keys.
    Falls back cleanly to Supported Manual Publishing Handoff when direct API publishing
    is unavailable or ineligible.
    """
    if approval.status != "approved" or approval.edited_video_id != edited_video.id:
        raise ApprovalRequiredError(
            "Explicit human approval ('approved') is mandatory prior to publishing."
        )

    slot_iso = (scheduled_for.isoformat() if scheduled_for else "immediate")
    idem_key = compute_publish_idempotency_key(
        tenant_id, edited_video.id, social_account.id if social_account else None, platform, slot_iso
    )
    existing = (
        await db.execute(
            select(PublishingSchedule).where(
                PublishingSchedule.tenant_id == tenant_id,
                PublishingSchedule.idempotency_key == idem_key,
            )
        )
    ).scalar_one_or_none()
    if existing:
        return existing

    schedule = PublishingSchedule(
        tenant_id=tenant_id,
        edited_video_id=edited_video.id,
        approval_request_id=approval.id,
        social_account_id=social_account.id if social_account else None,
        platform=platform,
        publish_mode=publish_mode,
        scheduled_for=scheduled_for,
        title=title[:300],
        caption=caption,
        hashtags=hashtags,
        platform_settings=platform_settings or {},
        idempotency_key=idem_key,
        status="queued",
    )
    db.add(schedule)
    await db.flush()

    if publish_mode == "manual_handoff" or social_account is None or not social_account.direct_publish_eligible:
        schedule.publish_mode = "manual_handoff"
        schedule.status = "manual_ready"
        db.add(
            PublishingHistory(
                tenant_id=tenant_id,
                schedule_id=schedule.id,
                platform=platform,
                status="manual_ready",
                response_payload={
                    "reason": "Direct publishing API account not connected or ineligible; prepared manual publishing package.",
                    "download_storage_key": edited_video.edited_storage_key,
                    "caption": caption,
                    "hashtags": hashtags,
                },
            )
        )
        await db.commit()
        return schedule

    if publish_mode == "immediate":
        await execute_publish_job(db, tenant_id=tenant_id, schedule=schedule, account=social_account, edited_video=edited_video)

    await db.commit()
    return schedule


async def execute_publish_job(
    db: AsyncSession,
    *,
    tenant_id: str,
    schedule: PublishingSchedule,
    account: SocialMediaAccount,
    edited_video: EditedVideo,
) -> PublishingHistory:
    schedule.status = "publishing"
    await db.flush()

    video_path = storage_service.resolve_tenant_file(tenant_id, edited_video.edited_storage_key)
    access_token = decrypt_secret(account.encrypted_access_token, tenant_id)
    try:
        res = await social_client.publish_video(
            platform=schedule.platform,
            access_token=access_token,
            external_account_id=account.external_account_id,
            video_file_path=str(video_path),
            title=schedule.title,
            caption=schedule.caption,
            hashtags=schedule.hashtags,
            platform_settings=schedule.platform_settings,
        )
        schedule.status = "published"
        hist = PublishingHistory(
            tenant_id=tenant_id,
            schedule_id=schedule.id,
            platform=schedule.platform,
            external_post_id=res.get("external_post_id"),
            published_url=res.get("published_url"),
            status="published",
            response_payload=res.get("raw", {}),
            published_at=datetime.now(timezone.utc),
        )
        db.add(hist)
        await create_notification(
            db,
            tenant_id=tenant_id,
            title=f"Published to {schedule.platform.title()}",
            message=f"Video published: {res.get('published_url') or res.get('external_post_id')}",
            category="publishing",
            link_url="/dashboard/calendar",
        )
        await db.flush()
        return hist
    except ProviderConfigurationError as exc:
        # Offer supported manual fallback if official API prerequisites aren't met
        schedule.status = "manual_ready"
        schedule.error_message = exc.message
        hist = PublishingHistory(
            tenant_id=tenant_id,
            schedule_id=schedule.id,
            platform=schedule.platform,
            status="manual_ready",
            response_payload={"fallback_reason": exc.message, "storage_key": edited_video.edited_storage_key},
        )
        db.add(hist)
        await db.flush()
        return hist
    except Exception as exc:
        schedule.retry_count += 1
        schedule.status = "failed"
        schedule.error_message = str(exc)
        hist = PublishingHistory(
            tenant_id=tenant_id,
            schedule_id=schedule.id,
            platform=schedule.platform,
            status="failed",
            response_payload={"error": str(exc)},
        )
        db.add(hist)
        await db.flush()
        return hist
