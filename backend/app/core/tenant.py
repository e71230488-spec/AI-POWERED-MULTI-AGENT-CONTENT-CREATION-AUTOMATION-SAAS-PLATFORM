from dataclasses import dataclass
from typing import Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, set_pg_tenant_context
from app.core.rbac import has_permission
from app.core.security import decode_token
from app.models.tenant import Tenant, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class TenantContext:
    user_id: str
    tenant_id: str
    organization_id: str
    role: str
    is_super_admin: bool
    email: str


async def get_current_context(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> TenantContext:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "not_authenticated", "message": "Missing bearer token"},
        )
    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "token_expired", "message": "Access token expired"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_token", "message": "Invalid access token"},
        ) from exc

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_token_type", "message": "Access token required"},
        )

    user_id = str(payload.get("sub", ""))
    tenant_id = str(payload.get("tid", ""))
    org_id = str(payload.get("oid", ""))
    role = str(payload.get("role", ""))
    is_super_admin = bool(payload.get("sa", False))

    user_res = await db.execute(select(User).where(User.id == user_id))
    user = user_res.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "inactive_user", "message": "User account is inactive or missing"},
        )

    if not is_super_admin:
        if user.tenant_id != tenant_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "tenant_mismatch", "message": "Token tenant does not match user"},
            )
        tenant_res = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = tenant_res.scalar_one_or_none()
        if not tenant or tenant.status == "suspended":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "tenant_suspended", "message": "Organization workspace is suspended"},
            )
        await set_pg_tenant_context(db, tenant_id)

    ctx = TenantContext(
        user_id=user.id,
        tenant_id=tenant_id,
        organization_id=org_id,
        role=role,
        is_super_admin=is_super_admin or user.is_super_admin,
        email=user.email,
    )
    request.state.tenant_context = ctx
    return ctx


def require_permission(permission: str) -> Callable[[TenantContext], TenantContext]:
    async def _dependency(ctx: TenantContext = Depends(get_current_context)) -> TenantContext:
        if not has_permission(ctx.role, permission, is_super_admin=ctx.is_super_admin):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "insufficient_permissions",
                    "message": f"Role '{ctx.role}' lacks permission '{permission}'",
                },
            )
        return ctx

    return _dependency


async def require_super_admin(ctx: TenantContext = Depends(get_current_context)) -> TenantContext:
    if not ctx.is_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "super_admin_required", "message": "Super Admin privileges required"},
        )
    return ctx
