from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import encrypt_secret, mask_secret
from app.core.tenant import TenantContext, get_current_context, require_permission
from app.models.billing import (
    AICreditBalance,
    Payment,
    Subscription,
    SubscriptionPlan,
    UsageTransaction,
)
from app.models.media import GeneratedVideo, Script
from app.models.orchestration import Notification
from app.models.publishing import ApprovalRequest, PublishingSchedule
from app.models.research import Competitor, ResearchTopic
from app.models.tenant import AIProviderCredential
from app.models.workspace import Campaign
from app.schemas import AICredentialUpsert, CheckoutCreateRequest
from app.services.audit_service import record_audit
from app.services.billing_service import get_active_subscription_and_plan
from app.services.providers.stripe_billing import stripe_client

router = APIRouter(tags=["Billing, Analytics & Settings"])


@router.get("/billing/plans")
async def list_plans(
    ctx: TenantContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(SubscriptionPlan)
            .where(SubscriptionPlan.is_active.is_(True))
            .order_by(SubscriptionPlan.monthly_price_cents.asc())
        )
    ).scalars().all()
    return [
        {
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "description": p.description,
            "monthly_price_cents": p.monthly_price_cents,
            "annual_price_cents": p.annual_price_cents,
            "currency": p.currency,
            "max_users": p.max_users,
            "max_workspaces": p.max_workspaces,
            "max_niches": p.max_niches,
            "monthly_ai_credits": p.monthly_ai_credits,
            "max_short_form_videos": p.max_short_form_videos,
            "max_long_form_videos": p.max_long_form_videos,
            "storage_limit_mb": p.storage_limit_mb,
            "max_social_accounts": p.max_social_accounts,
            "feature_flags": p.feature_flags,
        }
        for p in rows
    ]


@router.get("/billing/subscription")
async def get_subscription_status(
    ctx: TenantContext = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    sub, plan = await get_active_subscription_and_plan(db, ctx.tenant_id)
    bal = (
        await db.execute(select(AICreditBalance).where(AICreditBalance.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    txs = (
        await db.execute(
            select(UsageTransaction)
            .where(UsageTransaction.tenant_id == ctx.tenant_id)
            .order_by(UsageTransaction.created_at.desc())
            .limit(30)
        )
    ).scalars().all()
    return {
        "subscription": {
            "id": sub.id,
            "status": sub.status,
            "billing_cycle": sub.billing_cycle,
            "current_period_start": sub.current_period_start,
            "current_period_end": sub.current_period_end,
            "short_form_used_this_period": sub.short_form_used_this_period,
            "long_form_used_this_period": sub.long_form_used_this_period,
        },
        "plan": {
            "id": plan.id,
            "code": plan.code,
            "name": plan.name,
            "monthly_price_cents": plan.monthly_price_cents,
            "monthly_ai_credits": plan.monthly_ai_credits,
            "max_short_form_videos": plan.max_short_form_videos,
            "max_long_form_videos": plan.max_long_form_videos,
            "max_workspaces": plan.max_workspaces,
            "max_niches": plan.max_niches,
            "max_users": plan.max_users,
            "max_social_accounts": plan.max_social_accounts,
        },
        "credits": {
            "available_credits": bal.available_credits if bal else 0,
            "reserved_credits": bal.reserved_credits if bal else 0,
            "lifetime_used": bal.lifetime_used if bal else 0,
        },
        "transactions": [
            {
                "id": t.id,
                "tx_type": t.tx_type,
                "credits_delta": t.credits_delta,
                "action_name": t.action_name,
                "provider_name": t.provider_name,
                "created_at": t.created_at,
            }
            for t in txs
        ],
    }


@router.post("/billing/checkout")
async def create_checkout(
    payload: CheckoutCreateRequest,
    ctx: TenantContext = Depends(require_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
):
    plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == payload.plan_id))).scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Plan not found"})
    return stripe_client.create_checkout_session(
        tenant_id=ctx.tenant_id,
        plan_id=plan.id,
        stripe_price_id=plan.stripe_price_id or "",
        customer_email=ctx.email,
        success_url=payload.success_url,
        cancel_url=payload.cancel_url,
    )


@router.post("/billing/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(default=""),
    db: AsyncSession = Depends(get_db),
):
    raw_body = await request.body()
    event = stripe_client.verify_webhook_event(raw_body, stripe_signature)
    etype = event.get("type", "")
    obj = event.get("data", {}).get("object", {})
    meta = obj.get("metadata", {})
    tenant_id = meta.get("tenant_id")
    plan_id = meta.get("plan_id")

    if etype == "checkout.session.completed" and tenant_id and plan_id:
        plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == plan_id))).scalar_one_or_none()
        sub = (
            await db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id).order_by(Subscription.created_at.desc()).limit(1)
            )
        ).scalar_one_or_none()
        if plan and sub:
            now = datetime.now(timezone.utc)
            sub.plan_id = plan.id
            sub.status = "active"
            sub.stripe_customer_id = obj.get("customer")
            sub.stripe_subscription_id = obj.get("subscription")
            sub.current_period_start = now
            sub.current_period_end = now + timedelta(days=30)
            sub.short_form_used_this_period = 0
            sub.long_form_used_this_period = 0

            bal = (await db.execute(select(AICreditBalance).where(AICreditBalance.tenant_id == tenant_id))).scalar_one()
            bal.available_credits += plan.monthly_ai_credits
            db.add(
                Payment(
                    tenant_id=tenant_id,
                    subscription_id=sub.id,
                    amount_cents=plan.monthly_price_cents,
                    currency=plan.currency,
                    status="succeeded",
                    provider="stripe",
                    external_payment_id=obj.get("payment_intent") or obj.get("id"),
                    invoice_number=f"INV-{int(now.timestamp())}",
                    paid_at=now,
                )
            )
            await db.commit()
    return {"received": True, "type": etype}


@router.get("/billing/invoices")
async def list_invoices(
    ctx: TenantContext = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(Payment).where(Payment.tenant_id == ctx.tenant_id).order_by(Payment.created_at.desc()))
    ).scalars().all()
    return [
        {
            "id": p.id,
            "invoice_number": p.invoice_number,
            "amount_cents": p.amount_cents,
            "currency": p.currency,
            "status": p.status,
            "paid_at": p.paid_at,
        }
        for p in rows
    ]


@router.get("/analytics/overview")
async def analytics_overview(
    ctx: TenantContext = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    t = ctx.tenant_id
    total_campaigns = (await db.execute(select(func.count(Campaign.id)).where(Campaign.tenant_id == t))).scalar_one()
    total_topics = (await db.execute(select(func.count(ResearchTopic.id)).where(ResearchTopic.tenant_id == t))).scalar_one()
    total_competitors = (await db.execute(select(func.count(Competitor.id)).where(Competitor.tenant_id == t))).scalar_one()
    total_scripts = (await db.execute(select(func.count(Script.id)).where(Script.tenant_id == t))).scalar_one()
    total_videos = (await db.execute(select(func.count(GeneratedVideo.id)).where(GeneratedVideo.tenant_id == t))).scalar_one()
    short_videos = (
        await db.execute(
            select(func.count(GeneratedVideo.id)).where(
                GeneratedVideo.tenant_id == t, GeneratedVideo.video_format == "short_form"
            )
        )
    ).scalar_one()
    long_videos = (
        await db.execute(
            select(func.count(GeneratedVideo.id)).where(
                GeneratedVideo.tenant_id == t, GeneratedVideo.video_format == "long_form"
            )
        )
    ).scalar_one()
    awaiting_approval = (
        await db.execute(
            select(func.count(ApprovalRequest.id)).where(
                ApprovalRequest.tenant_id == t, ApprovalRequest.status == "pending"
            )
        )
    ).scalar_one()
    approved_videos = (
        await db.execute(
            select(func.count(ApprovalRequest.id)).where(
                ApprovalRequest.tenant_id == t, ApprovalRequest.status == "approved"
            )
        )
    ).scalar_one()
    published_videos = (
        await db.execute(
            select(func.count(PublishingSchedule.id)).where(
                PublishingSchedule.tenant_id == t, PublishingSchedule.status == "published"
            )
        )
    ).scalar_one()
    failed_uploads = (
        await db.execute(
            select(func.count(PublishingSchedule.id)).where(
                PublishingSchedule.tenant_id == t, PublishingSchedule.status == "failed"
            )
        )
    ).scalar_one()
    bal = (await db.execute(select(AICreditBalance).where(AICreditBalance.tenant_id == t))).scalar_one_or_none()
    return {
        "total_campaigns": total_campaigns,
        "total_researched_topics": total_topics,
        "competitors_analyzed": total_competitors,
        "scripts_generated": total_scripts,
        "videos_generated": total_videos,
        "short_form_videos": short_videos,
        "long_form_videos": long_videos,
        "videos_awaiting_approval": awaiting_approval,
        "approved_videos": approved_videos,
        "published_videos": published_videos,
        "failed_uploads": failed_uploads,
        "available_ai_credits": bal.available_credits if bal else 0,
        "monthly_usage_credits": bal.lifetime_used if bal else 0,
    }


@router.get("/settings/ai-credentials")
async def list_ai_credentials(
    ctx: TenantContext = Depends(require_permission("settings:credentials")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(AIProviderCredential).where(AIProviderCredential.tenant_id == ctx.tenant_id))
    ).scalars().all()
    return [
        {
            "id": c.id,
            "provider_name": c.provider_name,
            "key_hint": c.key_hint,
            "is_active": c.is_active,
            "updated_at": c.updated_at,
        }
        for c in rows
    ]


@router.put("/settings/ai-credentials")
async def upsert_ai_credential(
    payload: AICredentialUpsert,
    ctx: TenantContext = Depends(require_permission("settings:credentials")),
    db: AsyncSession = Depends(get_db),
):
    existing = (
        await db.execute(
            select(AIProviderCredential).where(
                AIProviderCredential.tenant_id == ctx.tenant_id,
                AIProviderCredential.provider_name == payload.provider_name,
            )
        )
    ).scalar_one_or_none()
    encrypted = encrypt_secret(payload.api_key, ctx.tenant_id)
    hint = mask_secret(payload.api_key)
    if existing:
        existing.encrypted_api_key = encrypted
        existing.key_hint = hint
        existing.extra_config = payload.extra_config
        existing.is_active = True
    else:
        db.add(
            AIProviderCredential(
                tenant_id=ctx.tenant_id,
                provider_name=payload.provider_name,
                encrypted_api_key=encrypted,
                key_hint=hint,
                extra_config=payload.extra_config,
            )
        )
    await record_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        action="ai_credential_updated",
        resource_type="ai_provider_credential",
        details={"provider_name": payload.provider_name},
    )
    await db.commit()
    return {"provider_name": payload.provider_name, "key_hint": hint, "status": "saved_encrypted"}


@router.get("/notifications")
async def list_notifications(
    ctx: TenantContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Notification)
            .where(Notification.tenant_id == ctx.tenant_id)
            .order_by(Notification.created_at.desc())
            .limit(40)
        )
    ).scalars().all()
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "is_read": n.is_read,
            "link_url": n.link_url,
            "created_at": n.created_at,
        }
        for n in rows
    ]


@router.patch("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    ctx: TenantContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    n = (
        await db.execute(
            select(Notification).where(Notification.id == notification_id, Notification.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not n:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Notification not found"})
    n.is_read = True
    await db.commit()
    return {"id": n.id, "is_read": True}
