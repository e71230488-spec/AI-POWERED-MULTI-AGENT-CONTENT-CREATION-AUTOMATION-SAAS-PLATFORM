import re
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rbac import RoleName
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.tenant import TenantContext, get_current_context, require_permission
from app.models.billing import AICreditBalance, Subscription, SubscriptionPlan, UsageTransaction
from app.models.tenant import Organization, OrganizationMember, Tenant, User
from app.models.workspace import Campaign, Niche, Workspace
from app.schemas import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse
from app.services.audit_service import record_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "org"
    return base[:80]


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail={"code": "email_exists", "message": "Email already registered"})

    base_slug = _slugify(payload.organization_name)
    slug = f"{base_slug}-{int(datetime.now(timezone.utc).timestamp())}"

    tenant = Tenant(name=payload.organization_name, slug=slug, status="active")
    db.add(tenant)
    await db.flush()

    org = Organization(tenant_id=tenant.id, name=payload.organization_name, industry=payload.industry)
    db.add(org)
    await db.flush()

    user = User(
        tenant_id=tenant.id,
        email=payload.email.lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        is_active=True,
        is_super_admin=False,
    )
    db.add(user)
    await db.flush()

    db.add(
        OrganizationMember(
            tenant_id=tenant.id,
            organization_id=org.id,
            user_id=user.id,
            role_name=RoleName.ORGANIZATION_OWNER.value,
        )
    )

    # Default initial Workspace
    ws = Workspace(
        tenant_id=tenant.id,
        organization_id=org.id,
        name=f"{payload.organization_name} Main Workspace",
        description="Default content automation workspace",
    )
    db.add(ws)

    # Provision Free Trial Subscription & AI Credits
    plan_res = await db.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.code == "free_trial", SubscriptionPlan.is_active.is_(True))
    )
    plan = plan_res.scalar_one_or_none()
    if not plan:
        plan = (await db.execute(select(SubscriptionPlan).limit(1))).scalar_one()

    now = datetime.now(timezone.utc)
    db.add(
        Subscription(
            tenant_id=tenant.id,
            plan_id=plan.id,
            status="trialing",
            billing_cycle="monthly",
            current_period_start=now,
            current_period_end=now + timedelta(days=14),
        )
    )
    bal = AICreditBalance(tenant_id=tenant.id, available_credits=plan.monthly_ai_credits)
    db.add(bal)
    await db.flush()
    db.add(
        UsageTransaction(
            tenant_id=tenant.id,
            credit_balance_id=bal.id,
            tx_type="monthly_reset",
            credits_delta=plan.monthly_ai_credits,
            action_name="initial_trial_credits",
        )
    )
    await record_audit(
        db,
        tenant_id=tenant.id,
        actor_user_id=user.id,
        action="tenant_registered",
        resource_type="tenant",
        resource_id=tenant.id,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()

    access = create_access_token(
        user_id=user.id,
        tenant_id=tenant.id,
        organization_id=org.id,
        role=RoleName.ORGANIZATION_OWNER.value,
        is_super_admin=False,
    )
    refresh = create_refresh_token(user_id=user.id, tenant_id=tenant.id)
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        user={
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "tenant_id": tenant.id,
            "organization_id": org.id,
            "role": RoleName.ORGANIZATION_OWNER.value,
            "is_super_admin": False,
        },
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.email == payload.email.lower()))).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail={"code": "invalid_credentials", "message": "Invalid email or password"})
    if not user.is_active:
        raise HTTPException(status_code=403, detail={"code": "user_inactive", "message": "Account disabled"})

    tenant = (await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))).scalar_one()
    if tenant.status == "suspended" and not user.is_super_admin:
        raise HTTPException(status_code=403, detail={"code": "tenant_suspended", "message": "Organization suspended"})

    mem = (
        await db.execute(select(OrganizationMember).where(OrganizationMember.user_id == user.id).limit(1))
    ).scalar_one_or_none()
    role = mem.role_name if mem else (RoleName.SUPER_ADMIN.value if user.is_super_admin else RoleName.EDITOR_REVIEWER.value)
    org_id = mem.organization_id if mem else ""

    await record_audit(
        db,
        tenant_id=tenant.id,
        actor_user_id=user.id,
        action="user_login",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()

    access = create_access_token(
        user_id=user.id,
        tenant_id=tenant.id,
        organization_id=org_id,
        role=role,
        is_super_admin=user.is_super_admin,
    )
    refresh = create_refresh_token(user_id=user.id, tenant_id=tenant.id)
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        user={
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "tenant_id": tenant.id,
            "organization_id": org_id,
            "role": role,
            "is_super_admin": user.is_super_admin,
        },
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        data = decode_token(payload.refresh_token)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail={"code": "invalid_refresh", "message": "Invalid refresh token"}) from exc
    if data.get("type") != "refresh":
        raise HTTPException(status_code=401, detail={"code": "invalid_refresh", "message": "Refresh token required"})

    user = (await db.execute(select(User).where(User.id == data["sub"]))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail={"code": "inactive_user", "message": "User inactive"})
    mem = (
        await db.execute(select(OrganizationMember).where(OrganizationMember.user_id == user.id).limit(1))
    ).scalar_one_or_none()
    role = mem.role_name if mem else RoleName.EDITOR_REVIEWER.value
    org_id = mem.organization_id if mem else ""
    access = create_access_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        organization_id=org_id,
        role=role,
        is_super_admin=user.is_super_admin,
    )
    return TokenResponse(
        access_token=access,
        refresh_token=create_refresh_token(user_id=user.id, tenant_id=user.tenant_id),
        user={
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "tenant_id": user.tenant_id,
            "organization_id": org_id,
            "role": role,
            "is_super_admin": user.is_super_admin,
        },
    )


@router.get("/me")
async def me(ctx: TenantContext = Depends(get_current_context), db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.id == ctx.user_id))).scalar_one()
    org = (await db.execute(select(Organization).where(Organization.tenant_id == ctx.tenant_id).limit(1))).scalar_one_or_none()
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "tenant_id": ctx.tenant_id,
        "organization_id": ctx.organization_id,
        "organization_name": org.name if org else "",
        "role": ctx.role,
        "is_super_admin": ctx.is_super_admin,
    }


@router.post("/export-data")
async def export_tenant_data(
    ctx: TenantContext = Depends(require_permission("org:export")),
    db: AsyncSession = Depends(get_db),
):
    workspaces = (await db.execute(select(Workspace).where(Workspace.tenant_id == ctx.tenant_id))).scalars().all()
    niches = (await db.execute(select(Niche).where(Niche.tenant_id == ctx.tenant_id))).scalars().all()
    campaigns = (await db.execute(select(Campaign).where(Campaign.tenant_id == ctx.tenant_id))).scalars().all()
    await record_audit(db, tenant_id=ctx.tenant_id, actor_user_id=ctx.user_id, action="data_exported", resource_type="tenant", resource_id=ctx.tenant_id)
    await db.commit()
    return {
        "tenant_id": ctx.tenant_id,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "workspaces": [{"id": w.id, "name": w.name} for w in workspaces],
        "niches": [{"id": n.id, "name": n.name, "industry": n.industry} for n in niches],
        "campaigns": [{"id": c.id, "name": c.name, "status": c.status} for c in campaigns],
    }


@router.delete("/account")
async def delete_account(
    ctx: TenantContext = Depends(require_permission("org:delete")),
    db: AsyncSession = Depends(get_db),
):
    tenant = (await db.execute(select(Tenant).where(Tenant.id == ctx.tenant_id))).scalar_one()
    tenant.status = "deleted"
    users = (await db.execute(select(User).where(User.tenant_id == ctx.tenant_id))).scalars().all()
    for u in users:
        u.is_active = False
    await record_audit(db, tenant_id=ctx.tenant_id, actor_user_id=ctx.user_id, action="account_deleted", resource_type="tenant", resource_id=ctx.tenant_id)
    await db.commit()
    return {"status": "deleted", "tenant_id": ctx.tenant_id}
