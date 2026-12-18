from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import QuotaExceededError
from app.models.billing import (
    AICreditBalance,
    Subscription,
    SubscriptionPlan,
    UsageTransaction,
)
from app.models.tenant import OrganizationMember
from app.models.workspace import Niche, Workspace
from app.models.publishing import SocialMediaAccount


CREDIT_RATE_CARD = {
    "topic_research": 10,
    "competitor_analysis": 15,
    "script_generation": 8,
    "voiceover_generation": 12,
    "short_form_video_generation": 35,
    "long_form_video_generation": 90,
    "ffmpeg_post_production": 5,
    "social_publish": 2,
}


async def get_active_subscription_and_plan(
    db: AsyncSession, tenant_id: str
) -> tuple[Subscription, SubscriptionPlan]:
    sub_res = await db.execute(
        select(Subscription)
        .where(Subscription.tenant_id == tenant_id)
        .order_by(Subscription.created_at.desc())
        .limit(1)
    )
    sub = sub_res.scalar_one_or_none()
    if not sub:
        raise QuotaExceededError("No subscription found for tenant", code="no_subscription")

    if sub.status in ("expired", "canceled"):
        raise QuotaExceededError(
            f"Subscription is {sub.status}. Please renew or upgrade to continue.",
            code="subscription_inactive",
        )
    now = datetime.now(timezone.utc)
    period_end = sub.current_period_end
    if period_end.tzinfo is None:
        period_end = period_end.replace(tzinfo=timezone.utc)
    if period_end < now and sub.status == "trialing":
        sub.status = "expired"
        await db.commit()
        raise QuotaExceededError(
            "Free trial has expired. Please upgrade to a paid plan.",
            code="trial_expired",
        )

    plan_res = await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == sub.plan_id))
    plan = plan_res.scalar_one()
    return sub, plan


async def check_resource_quota(db: AsyncSession, tenant_id: str, resource: str) -> None:
    sub, plan = await get_active_subscription_and_plan(db, tenant_id)

    if resource == "workspace":
        count = (
            await db.execute(select(func.count(Workspace.id)).where(Workspace.tenant_id == tenant_id))
        ).scalar_one()
        if count >= plan.max_workspaces:
            raise QuotaExceededError(
                f"Workspace limit reached ({count}/{plan.max_workspaces}) for plan '{plan.name}'."
            )
    elif resource == "niche":
        count = (
            await db.execute(select(func.count(Niche.id)).where(Niche.tenant_id == tenant_id))
        ).scalar_one()
        if count >= plan.max_niches:
            raise QuotaExceededError(
                f"Niche limit reached ({count}/{plan.max_niches}) for plan '{plan.name}'."
            )
    elif resource == "user":
        count = (
            await db.execute(
                select(func.count(OrganizationMember.id)).where(OrganizationMember.tenant_id == tenant_id)
            )
        ).scalar_one()
        if count >= plan.max_users:
            raise QuotaExceededError(
                f"Team member limit reached ({count}/{plan.max_users}) for plan '{plan.name}'."
            )
    elif resource == "social_account":
        count = (
            await db.execute(
                select(func.count(SocialMediaAccount.id)).where(SocialMediaAccount.tenant_id == tenant_id)
            )
        ).scalar_one()
        if count >= plan.max_social_accounts:
            raise QuotaExceededError(
                f"Connected social account limit reached ({count}/{plan.max_social_accounts}) for plan '{plan.name}'."
            )
    elif resource == "short_form_video":
        if sub.short_form_used_this_period >= plan.max_short_form_videos:
            raise QuotaExceededError(
                f"Monthly short-form video limit reached ({sub.short_form_used_this_period}/{plan.max_short_form_videos})."
            )
    elif resource == "long_form_video":
        if sub.long_form_used_this_period >= plan.max_long_form_videos:
            raise QuotaExceededError(
                f"Monthly long-form video limit reached ({sub.long_form_used_this_period}/{plan.max_long_form_videos})."
            )


async def reserve_credits(
    db: AsyncSession,
    tenant_id: str,
    action_name: str,
    credits_required: Optional[int] = None,
    provider_name: str = "internal",
    reference_id: Optional[str] = None,
) -> UsageTransaction:
    await get_active_subscription_and_plan(db, tenant_id)
    amount = credits_required if credits_required is not None else CREDIT_RATE_CARD.get(action_name, 5)

    bal_res = await db.execute(select(AICreditBalance).where(AICreditBalance.tenant_id == tenant_id))
    balance = bal_res.scalar_one_or_none()
    if not balance or balance.available_credits < amount:
        avail = balance.available_credits if balance else 0
        raise QuotaExceededError(
            f"Insufficient AI credits for '{action_name}': required {amount}, available {avail}.",
            code="insufficient_credits",
        )

    balance.available_credits -= amount
    balance.reserved_credits += amount
    tx = UsageTransaction(
        tenant_id=tenant_id,
        credit_balance_id=balance.id,
        tx_type="reserve",
        credits_delta=-amount,
        action_name=action_name,
        provider_name=provider_name,
        reference_id=reference_id,
    )
    db.add(tx)
    await db.flush()
    return tx


async def commit_reserved_credits(
    db: AsyncSession,
    tenant_id: str,
    amount: int,
    action_name: str,
    provider_name: str = "internal",
    reference_id: Optional[str] = None,
) -> None:
    bal_res = await db.execute(select(AICreditBalance).where(AICreditBalance.tenant_id == tenant_id))
    balance = bal_res.scalar_one()
    actual = min(amount, balance.reserved_credits)
    balance.reserved_credits -= actual
    balance.lifetime_used += actual
    db.add(
        UsageTransaction(
            tenant_id=tenant_id,
            credit_balance_id=balance.id,
            tx_type="commit",
            credits_delta=0,
            action_name=action_name,
            provider_name=provider_name,
            reference_id=reference_id,
            metadata_json={"committed_credits": actual},
        )
    )
    await db.flush()


async def release_reserved_credits(
    db: AsyncSession,
    tenant_id: str,
    amount: int,
    action_name: str,
    reference_id: Optional[str] = None,
) -> None:
    bal_res = await db.execute(select(AICreditBalance).where(AICreditBalance.tenant_id == tenant_id))
    balance = bal_res.scalar_one_or_none()
    if not balance:
        return
    refund = min(amount, balance.reserved_credits)
    if refund <= 0:
        return
    balance.reserved_credits -= refund
    balance.available_credits += refund
    db.add(
        UsageTransaction(
            tenant_id=tenant_id,
            credit_balance_id=balance.id,
            tx_type="release",
            credits_delta=refund,
            action_name=action_name,
            provider_name="internal",
            reference_id=reference_id,
        )
    )
    await db.flush()


async def increment_video_usage(db: AsyncSession, tenant_id: str, video_format: str) -> None:
    sub, _ = await get_active_subscription_and_plan(db, tenant_id)
    if video_format == "long_form":
        sub.long_form_used_this_period += 1
    else:
        sub.short_form_used_this_period += 1
    await db.flush()
