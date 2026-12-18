from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.tenant import TenantContext, require_super_admin
from app.models.billing import (
    AICreditBalance,
    Payment,
    Subscription,
    SubscriptionPlan,
    UsageTransaction,
)
from app.models.media import GeneratedVideo
from app.models.orchestration import AgentExecutionLog, AuditLog, WorkflowRun
from app.models.tenant import Tenant, User
from app.schemas import CreditAdjustRequest, PlanAdminUpsert, TenantStatusUpdate
from app.services.audit_service import record_audit

router = APIRouter(prefix="/admin", tags=["Super Admin Portal"])


@router.get("/overview")
async def admin_overview(
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    total_tenants = (await db.execute(select(func.count(Tenant.id)))).scalar_one()
    active_tenants = (await db.execute(select(func.count(Tenant.id)).where(Tenant.status == "active"))).scalar_one()
    suspended_tenants = (
        await db.execute(select(func.count(Tenant.id)).where(Tenant.status == "suspended"))
    ).scalar_one()
    total_users = (await db.execute(select(func.count(User.id)))).scalar_one()
    total_videos = (await db.execute(select(func.count(GeneratedVideo.id)))).scalar_one()
    total_revenue_cents = (
        await db.execute(select(func.coalesce(func.sum(Payment.amount_cents), 0)).where(Payment.status == "succeeded"))
    ).scalar_one()
    failed_jobs = (
        await db.execute(select(func.count(WorkflowRun.id)).where(WorkflowRun.status == "failed"))
    ).scalar_one()
    return {
        "total_clients": total_tenants,
        "active_organizations": active_tenants,
        "suspended_organizations": suspended_tenants,
        "total_users": total_users,
        "total_videos_generated": total_videos,
        "total_revenue_cents": int(total_revenue_cents or 0),
        "failed_workflow_jobs": failed_jobs,
    }


@router.get("/tenants")
async def admin_list_tenants(
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    tenants = (await db.execute(select(Tenant).order_by(Tenant.created_at.desc()))).scalars().all()
    results = []
    for t in tenants:
        bal = (await db.execute(select(AICreditBalance).where(AICreditBalance.tenant_id == t.id))).scalar_one_or_none()
        sub = (
            await db.execute(select(Subscription).where(Subscription.tenant_id == t.id).order_by(Subscription.created_at.desc()).limit(1))
        ).scalar_one_or_none()
        plan_name = ""
        if sub:
            plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == sub.plan_id))).scalar_one_or_none()
            plan_name = plan.name if plan else ""
        results.append(
            {
                "id": t.id,
                "name": t.name,
                "slug": t.slug,
                "status": t.status,
                "plan_name": plan_name,
                "subscription_status": sub.status if sub else "none",
                "available_credits": bal.available_credits if bal else 0,
                "lifetime_used_credits": bal.lifetime_used if bal else 0,
                "created_at": t.created_at,
            }
        )
    return results


@router.patch("/tenants/{tenant_id}/status")
async def admin_update_tenant_status(
    tenant_id: str,
    payload: TenantStatusUpdate,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Tenant not found"})
    tenant.status = payload.status
    await record_audit(
        db,
        tenant_id=tenant.id,
        actor_user_id=ctx.user_id,
        action=f"admin_tenant_{payload.status}",
        resource_type="tenant",
        resource_id=tenant.id,
    )
    await db.commit()
    return {"id": tenant.id, "status": tenant.status}


@router.post("/tenants/{tenant_id}/credits")
async def admin_adjust_credits(
    tenant_id: str,
    payload: CreditAdjustRequest,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    bal = (await db.execute(select(AICreditBalance).where(AICreditBalance.tenant_id == tenant_id))).scalar_one_or_none()
    if not bal:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Tenant credit balance not found"})
    bal.available_credits = max(0, bal.available_credits + payload.credits_delta)
    db.add(
        UsageTransaction(
            tenant_id=tenant_id,
            credit_balance_id=bal.id,
            tx_type="admin_adjust",
            credits_delta=payload.credits_delta,
            action_name=payload.reason,
            provider_name="super_admin",
        )
    )
    await record_audit(
        db,
        tenant_id=tenant_id,
        actor_user_id=ctx.user_id,
        action="admin_credit_adjustment",
        resource_type="ai_credit_balance",
        resource_id=bal.id,
        details={"credits_delta": payload.credits_delta, "reason": payload.reason},
    )
    await db.commit()
    return {"tenant_id": tenant_id, "available_credits": bal.available_credits}


@router.get("/plans")
async def admin_list_plans(
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.monthly_price_cents.asc()))).scalars().all()
    return [
        {
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "description": p.description,
            "monthly_price_cents": p.monthly_price_cents,
            "annual_price_cents": p.annual_price_cents,
            "max_users": p.max_users,
            "max_workspaces": p.max_workspaces,
            "max_niches": p.max_niches,
            "monthly_ai_credits": p.monthly_ai_credits,
            "max_short_form_videos": p.max_short_form_videos,
            "max_long_form_videos": p.max_long_form_videos,
            "storage_limit_mb": p.storage_limit_mb,
            "max_social_accounts": p.max_social_accounts,
            "stripe_price_id": p.stripe_price_id,
            "is_active": p.is_active,
        }
        for p in rows
    ]


@router.post("/plans", status_code=status.HTTP_201_CREATED)
async def admin_upsert_plan(
    payload: PlanAdminUpsert,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.code == payload.code))).scalar_one_or_none()
    if plan:
        for k, v in payload.model_dump().items():
            setattr(plan, k, v)
    else:
        plan = SubscriptionPlan(**payload.model_dump())
        db.add(plan)
    await record_audit(
        db,
        tenant_id=None,
        actor_user_id=ctx.user_id,
        action="admin_plan_configured",
        resource_type="subscription_plan",
        details={"code": payload.code, "monthly_price_cents": payload.monthly_price_cents},
    )
    await db.commit()
    return {"id": plan.id, "code": plan.code, "name": plan.name, "monthly_price_cents": plan.monthly_price_cents}


@router.get("/logs/system")
async def admin_system_logs(
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(AgentExecutionLog).order_by(AgentExecutionLog.created_at.desc()).limit(100))
    ).scalars().all()
    return [
        {
            "id": l.id,
            "tenant_id": l.tenant_id,
            "agent_name": l.agent_name,
            "action": l.action,
            "status": l.status,
            "duration_ms": l.duration_ms,
            "error_detail": l.error_detail,
            "created_at": l.created_at,
        }
        for l in rows
    ]


@router.get("/logs/audit")
async def admin_audit_logs(
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100))).scalars().all()
    return [
        {
            "id": a.id,
            "tenant_id": a.tenant_id,
            "actor_user_id": a.actor_user_id,
            "action": a.action,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "ip_address": a.ip_address,
            "details": a.details,
            "created_at": a.created_at,
        }
        for a in rows
    ]
