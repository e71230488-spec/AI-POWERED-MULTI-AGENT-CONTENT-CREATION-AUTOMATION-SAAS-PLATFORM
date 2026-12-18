import secrets
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import encrypt_secret
from app.core.tenant import TenantContext, require_permission
from app.models.media import EditedVideo
from app.models.publishing import (
    ApprovalRequest,
    PublishingHistory,
    PublishingSchedule,
    SocialMediaAccount,
)
from app.schemas import ApprovalDecisionRequest, PublishScheduleRequest
from app.services.agents.publisher import (
    create_approval_request,
    decide_approval,
    execute_publish_job,
    schedule_and_maybe_publish,
)
from app.services.audit_service import record_audit
from app.services.billing_service import check_resource_quota
from app.services.providers.social import social_client

router = APIRouter(tags=["Approval & Social Publishing"])


class ApprovalCreateBody(BaseModel):
    edited_video_id: str
    target_platforms: List[str] = ["youtube"]
    caption_preview: str = ""
    hashtags_preview: List[str] = []


@router.get("/approvals")
async def list_approvals(
    ctx: TenantContext = Depends(require_permission("approval:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(ApprovalRequest)
            .where(ApprovalRequest.tenant_id == ctx.tenant_id)
            .order_by(ApprovalRequest.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": a.id,
            "edited_video_id": a.edited_video_id,
            "campaign_id": a.campaign_id,
            "status": a.status,
            "target_platforms": a.target_platforms,
            "caption_preview": a.caption_preview,
            "hashtags_preview": a.hashtags_preview,
            "reviewer_notes": a.reviewer_notes,
            "history_log": a.history_log,
            "decided_at": a.decided_at,
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.post("/approvals", status_code=status.HTTP_201_CREATED)
async def submit_for_approval(
    payload: ApprovalCreateBody,
    ctx: TenantContext = Depends(require_permission("video:write")),
    db: AsyncSession = Depends(get_db),
):
    ev = (
        await db.execute(
            select(EditedVideo).where(EditedVideo.id == payload.edited_video_id, EditedVideo.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not ev:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Edited video not found"})
    req = await create_approval_request(
        db,
        tenant_id=ctx.tenant_id,
        edited_video=ev,
        requested_by_user_id=ctx.user_id,
        target_platforms=payload.target_platforms,
        caption_preview=payload.caption_preview,
        hashtags_preview=payload.hashtags_preview,
    )
    return {"id": req.id, "status": req.status}


@router.post("/approvals/{approval_id}/decide")
async def decide_approval_endpoint(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    ctx: TenantContext = Depends(require_permission("approval:decide")),
    db: AsyncSession = Depends(get_db),
):
    req = (
        await db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.id == approval_id, ApprovalRequest.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not req:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Approval request not found"})
    updated = await decide_approval(
        db,
        tenant_id=ctx.tenant_id,
        approval=req,
        reviewer_user_id=ctx.user_id,
        decision=payload.decision,
        notes=payload.notes,
    )
    await record_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        action=f"approval_{payload.decision}",
        resource_type="approval_request",
        resource_id=updated.id,
    )
    await db.commit()
    return {"id": updated.id, "status": updated.status, "decided_at": updated.decided_at}


@router.get("/social/oauth/{platform}/authorize")
async def oauth_authorize(
    platform: str,
    ctx: TenantContext = Depends(require_permission("social:manage")),
    db: AsyncSession = Depends(get_db),
):
    await check_resource_quota(db, ctx.tenant_id, "social_account")
    state = f"{ctx.tenant_id}:{secrets.token_urlsafe(16)}"
    url = social_client.build_authorization_url(platform, state)
    return {"platform": platform, "authorization_url": url, "state": state}


@router.get("/social/oauth/{platform}/callback")
async def oauth_callback(
    platform: str,
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    tenant_id = state.split(":", 1)[0]
    token_data = await social_client.exchange_code(platform, code)
    access_token = token_data.get("access_token", "")
    refresh_token = token_data.get("refresh_token", "")
    acct = SocialMediaAccount(
        tenant_id=tenant_id,
        platform=platform,
        account_name=f"{platform.title()} Connected Account",
        external_account_id=str(token_data.get("open_id") or token_data.get("user_id") or "primary"),
        encrypted_access_token=encrypt_secret(access_token, tenant_id),
        encrypted_refresh_token=encrypt_secret(refresh_token, tenant_id) if refresh_token else "",
        scopes=str(token_data.get("scope", "")).split(),
        status="connected",
    )
    db.add(acct)
    await db.commit()
    return {"connected": True, "account_id": acct.id, "platform": platform}


@router.get("/social/accounts")
async def list_social_accounts(
    ctx: TenantContext = Depends(require_permission("social:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(SocialMediaAccount).where(SocialMediaAccount.tenant_id == ctx.tenant_id))
    ).scalars().all()
    return [
        {
            "id": a.id,
            "platform": a.platform,
            "account_name": a.account_name,
            "external_account_id": a.external_account_id,
            "direct_publish_eligible": a.direct_publish_eligible,
            "status": a.status,
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.delete("/social/accounts/{account_id}")
async def disconnect_social_account(
    account_id: str,
    ctx: TenantContext = Depends(require_permission("social:manage")),
    db: AsyncSession = Depends(get_db),
):
    acct = (
        await db.execute(
            select(SocialMediaAccount).where(
                SocialMediaAccount.id == account_id, SocialMediaAccount.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not acct:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Social account not found"})
    await db.delete(acct)
    await db.commit()
    return {"disconnected": True}


@router.post("/publishing/schedule", status_code=status.HTTP_201_CREATED)
async def schedule_publish(
    payload: PublishScheduleRequest,
    ctx: TenantContext = Depends(require_permission("publish:execute")),
    db: AsyncSession = Depends(get_db),
):
    ev = (
        await db.execute(
            select(EditedVideo).where(EditedVideo.id == payload.edited_video_id, EditedVideo.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    approval = (
        await db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.id == payload.approval_request_id, ApprovalRequest.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not ev or not approval:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Video or Approval not found"})

    account = None
    if payload.social_account_id:
        account = (
            await db.execute(
                select(SocialMediaAccount).where(
                    SocialMediaAccount.id == payload.social_account_id,
                    SocialMediaAccount.tenant_id == ctx.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if not account:
            raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Social account not found"})

    sched = await schedule_and_maybe_publish(
        db,
        tenant_id=ctx.tenant_id,
        edited_video=ev,
        approval=approval,
        platform=payload.platform,
        publish_mode=payload.publish_mode,
        title=payload.title,
        caption=payload.caption,
        hashtags=payload.hashtags,
        social_account=account,
        scheduled_for=payload.scheduled_for,
        platform_settings=payload.platform_settings,
    )
    return {
        "id": sched.id,
        "platform": sched.platform,
        "publish_mode": sched.publish_mode,
        "status": sched.status,
        "idempotency_key": sched.idempotency_key,
        "error_message": sched.error_message,
    }


@router.get("/publishing/calendar")
async def list_publishing_calendar(
    ctx: TenantContext = Depends(require_permission("campaign:read")),
    db: AsyncSession = Depends(get_db),
):
    schedules = (
        await db.execute(
            select(PublishingSchedule)
            .where(PublishingSchedule.tenant_id == ctx.tenant_id)
            .order_by(PublishingSchedule.created_at.desc())
        )
    ).scalars().all()
    items = []
    for s in schedules:
        hist = (
            await db.execute(
                select(PublishingHistory)
                .where(PublishingHistory.schedule_id == s.id, PublishingHistory.tenant_id == ctx.tenant_id)
                .order_by(PublishingHistory.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        items.append(
            {
                "id": s.id,
                "edited_video_id": s.edited_video_id,
                "platform": s.platform,
                "publish_mode": s.publish_mode,
                "scheduled_for": s.scheduled_for,
                "title": s.title,
                "status": s.status,
                "retry_count": s.retry_count,
                "error_message": s.error_message,
                "published_url": hist.published_url if hist else None,
                "external_post_id": hist.external_post_id if hist else None,
            }
        )
    return items


@router.post("/publishing/{schedule_id}/retry")
async def retry_publish(
    schedule_id: str,
    ctx: TenantContext = Depends(require_permission("publish:execute")),
    db: AsyncSession = Depends(get_db),
):
    sched = (
        await db.execute(
            select(PublishingSchedule).where(
                PublishingSchedule.id == schedule_id, PublishingSchedule.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not sched or not sched.social_account_id:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Retryable schedule not found"})
    if sched.status == "published":
        return {"status": "already_published"}
    account = (
        await db.execute(
            select(SocialMediaAccount).where(
                SocialMediaAccount.id == sched.social_account_id, SocialMediaAccount.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one()
    ev = (
        await db.execute(
            select(EditedVideo).where(EditedVideo.id == sched.edited_video_id, EditedVideo.tenant_id == ctx.tenant_id)
        )
    ).scalar_one()
    hist = await execute_publish_job(db, tenant_id=ctx.tenant_id, schedule=sched, account=account, edited_video=ev)
    await db.commit()
    return {"status": sched.status, "published_url": hist.published_url}
