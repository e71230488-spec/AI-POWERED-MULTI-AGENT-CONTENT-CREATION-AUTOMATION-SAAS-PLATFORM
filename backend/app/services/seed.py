from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rbac import ROLE_PERMISSIONS, RoleName
from app.core.security import hash_password
from app.models.billing import AICreditBalance, SubscriptionPlan
from app.models.tenant import Organization, OrganizationMember, Role, Tenant, User


DEFAULT_PLAN_TEMPLATES = [
    {
        "code": "free_trial",
        "name": "Free Trial",
        "description": "14-day evaluation workspace with core multi-agent pipeline access.",
        "monthly_price_cents": 0,
        "annual_price_cents": 0,
        "max_users": 2,
        "max_workspaces": 1,
        "max_niches": 2,
        "monthly_ai_credits": 250,
        "max_short_form_videos": 5,
        "max_long_form_videos": 1,
        "storage_limit_mb": 2048,
        "max_social_accounts": 2,
        "feature_flags": {
            "custom_avatars": False,
            "byok_credentials": False,
            "priority_queue": False,
            "api_export": True,
        },
    },
    {
        "code": "basic",
        "name": "Basic",
        "description": "For solo creators and boutique brands automating short-form channels.",
        "monthly_price_cents": 4900,
        "annual_price_cents": 47000,
        "max_users": 3,
        "max_workspaces": 2,
        "max_niches": 5,
        "monthly_ai_credits": 1500,
        "max_short_form_videos": 30,
        "max_long_form_videos": 4,
        "storage_limit_mb": 10240,
        "max_social_accounts": 5,
        "feature_flags": {
            "custom_avatars": False,
            "byok_credentials": True,
            "priority_queue": False,
            "api_export": True,
        },
    },
    {
        "code": "professional",
        "name": "Professional",
        "description": "Full-scale digital content agency automation across short and long-form video.",
        "monthly_price_cents": 14900,
        "annual_price_cents": 143000,
        "max_users": 10,
        "max_workspaces": 8,
        "max_niches": 20,
        "monthly_ai_credits": 6000,
        "max_short_form_videos": 120,
        "max_long_form_videos": 20,
        "storage_limit_mb": 51200,
        "max_social_accounts": 20,
        "feature_flags": {
            "custom_avatars": True,
            "byok_credentials": True,
            "priority_queue": True,
            "api_export": True,
        },
    },
    {
        "code": "enterprise",
        "name": "Enterprise",
        "description": "Multi-brand enterprise scale with dedicated quotas and custom SLAs.",
        "monthly_price_cents": 49900,
        "annual_price_cents": 479000,
        "max_users": 50,
        "max_workspaces": 50,
        "max_niches": 100,
        "monthly_ai_credits": 25000,
        "max_short_form_videos": 600,
        "max_long_form_videos": 100,
        "storage_limit_mb": 256000,
        "max_social_accounts": 100,
        "feature_flags": {
            "custom_avatars": True,
            "byok_credentials": True,
            "priority_queue": True,
            "api_export": True,
            "dedicated_support": True,
        },
    },
]


async def seed_core_data(db: AsyncSession) -> None:
    # Seed RBAC Roles
    for role_enum in RoleName:
        res = await db.execute(select(Role).where(Role.name == role_enum.value))
        if not res.scalar_one_or_none():
            db.add(
                Role(
                    name=role_enum.value,
                    description=role_enum.value.replace("_", " ").title(),
                    permissions=sorted(ROLE_PERMISSIONS[role_enum]),
                )
            )

    # Seed Configurable Subscription Plans (only if not already present so Admin edits persist)
    for tpl in DEFAULT_PLAN_TEMPLATES:
        res = await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.code == tpl["code"]))
        if not res.scalar_one_or_none():
            db.add(SubscriptionPlan(**tpl))

    # Optional Super Admin bootstrap when configured
    settings = get_settings()
    if settings.SUPER_ADMIN_EMAIL and settings.SUPER_ADMIN_PASSWORD:
        user_res = await db.execute(select(User).where(User.email == settings.SUPER_ADMIN_EMAIL))
        if not user_res.scalar_one_or_none():
            platform_tenant = Tenant(name="Platform Administration", slug="platform-admin", status="active")
            db.add(platform_tenant)
            await db.flush()
            org = Organization(tenant_id=platform_tenant.id, name="OmniStudio Platform Ops", industry="SaaS")
            db.add(org)
            await db.flush()
            admin_user = User(
                tenant_id=platform_tenant.id,
                email=settings.SUPER_ADMIN_EMAIL,
                full_name="Platform Super Admin",
                password_hash=hash_password(settings.SUPER_ADMIN_PASSWORD),
                is_active=True,
                is_super_admin=True,
            )
            db.add(admin_user)
            await db.flush()
            db.add(
                OrganizationMember(
                    tenant_id=platform_tenant.id,
                    organization_id=org.id,
                    user_id=admin_user.id,
                    role_name=RoleName.SUPER_ADMIN.value,
                )
            )
            db.add(AICreditBalance(tenant_id=platform_tenant.id, available_credits=999999))

    await db.commit()
