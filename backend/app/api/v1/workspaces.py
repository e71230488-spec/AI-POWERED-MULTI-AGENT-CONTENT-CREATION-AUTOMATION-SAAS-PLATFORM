from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import hash_password
from app.core.tenant import TenantContext, require_permission
from app.models.tenant import OrganizationMember, User
from app.models.workspace import Workspace
from app.schemas import TeamMemberInvite, TeamRoleUpdate, WorkspaceCreate
from app.services.audit_service import record_audit
from app.services.billing_service import check_resource_quota

router = APIRouter(tags=["Workspaces & Team"])


@router.get("/workspaces")
async def list_workspaces(
    ctx: TenantContext = Depends(require_permission("workspace:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(Workspace).where(Workspace.tenant_id == ctx.tenant_id).order_by(Workspace.created_at.desc()))
    ).scalars().all()
    return [
        {
            "id": w.id,
            "name": w.name,
            "description": w.description,
            "brand_voice": w.brand_voice,
            "default_language": w.default_language,
            "watermark_text": w.watermark_text,
            "created_at": w.created_at,
        }
        for w in rows
    ]


@router.post("/workspaces", status_code=status.HTTP_201_CREATED)
async def create_workspace(
    payload: WorkspaceCreate,
    ctx: TenantContext = Depends(require_permission("workspace:write")),
    db: AsyncSession = Depends(get_db),
):
    await check_resource_quota(db, ctx.tenant_id, "workspace")
    ws = Workspace(
        tenant_id=ctx.tenant_id,
        organization_id=ctx.organization_id,
        name=payload.name,
        description=payload.description,
        brand_voice=payload.brand_voice,
        default_language=payload.default_language,
        watermark_text=payload.watermark_text,
    )
    db.add(ws)
    await db.commit()
    return {"id": ws.id, "name": ws.name, "brand_voice": ws.brand_voice, "default_language": ws.default_language}


@router.delete("/workspaces/{workspace_id}")
async def delete_workspace(
    workspace_id: str,
    ctx: TenantContext = Depends(require_permission("workspace:write")),
    db: AsyncSession = Depends(get_db),
):
    ws = (
        await db.execute(
            select(Workspace).where(Workspace.id == workspace_id, Workspace.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not ws:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Workspace not found"})
    await db.delete(ws)
    await db.commit()
    return {"deleted": True}


@router.get("/team/members")
async def list_team_members(
    ctx: TenantContext = Depends(require_permission("team:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(OrganizationMember, User)
            .join(User, OrganizationMember.user_id == User.id)
            .where(OrganizationMember.tenant_id == ctx.tenant_id)
        )
    ).all()
    return [
        {
            "member_id": mem.id,
            "user_id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "role_name": mem.role_name,
            "status": mem.status,
            "is_active": u.is_active,
        }
        for mem, u in rows
    ]


@router.post("/team/members", status_code=status.HTTP_201_CREATED)
async def invite_team_member(
    payload: TeamMemberInvite,
    ctx: TenantContext = Depends(require_permission("team:manage")),
    db: AsyncSession = Depends(get_db),
):
    await check_resource_quota(db, ctx.tenant_id, "user")
    existing = (await db.execute(select(User).where(User.email == payload.email.lower()))).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail={"code": "email_exists", "message": "User email already exists"})

    user = User(
        tenant_id=ctx.tenant_id,
        email=payload.email.lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    await db.flush()
    mem = OrganizationMember(
        tenant_id=ctx.tenant_id,
        organization_id=ctx.organization_id,
        user_id=user.id,
        role_name=payload.role_name,
    )
    db.add(mem)
    await record_audit(
        db,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        action="team_member_added",
        resource_type="user",
        resource_id=user.id,
        details={"role": payload.role_name},
    )
    await db.commit()
    return {"member_id": mem.id, "user_id": user.id, "email": user.email, "role_name": mem.role_name}


@router.patch("/team/members/{member_id}")
async def update_team_member_role(
    member_id: str,
    payload: TeamRoleUpdate,
    ctx: TenantContext = Depends(require_permission("team:manage")),
    db: AsyncSession = Depends(get_db),
):
    mem = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.id == member_id,
                OrganizationMember.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not mem:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Member not found"})
    mem.role_name = payload.role_name
    await db.commit()
    return {"member_id": mem.id, "role_name": mem.role_name}
