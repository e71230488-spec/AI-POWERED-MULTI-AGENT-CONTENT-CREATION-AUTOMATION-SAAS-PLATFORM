from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.tenant import TenantContext, require_permission
from app.models.orchestration import AgentExecutionLog, WorkflowRun
from app.models.workspace import Campaign, Niche, Workspace
from app.schemas import CampaignCreate, NicheCreate, WorkflowResumeRequest, WorkflowStartRequest
from app.services.billing_service import check_resource_quota
from app.services.langgraph_workflow import resume_campaign_workflow, start_campaign_workflow
from app.workers.tasks import run_workflow_async

router = APIRouter(tags=["Niches & Campaigns"])


@router.get("/niches")
async def list_niches(
    ctx: TenantContext = Depends(require_permission("niche:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(Niche).where(Niche.tenant_id == ctx.tenant_id))).scalars().all()
    return [
        {
            "id": n.id,
            "workspace_id": n.workspace_id,
            "name": n.name,
            "industry": n.industry,
            "target_audience": n.target_audience,
            "seed_keywords": n.seed_keywords,
            "tone_preferences": n.tone_preferences,
        }
        for n in rows
    ]


@router.post("/niches", status_code=status.HTTP_201_CREATED)
async def create_niche(
    payload: NicheCreate,
    ctx: TenantContext = Depends(require_permission("niche:write")),
    db: AsyncSession = Depends(get_db),
):
    await check_resource_quota(db, ctx.tenant_id, "niche")
    ws = (
        await db.execute(
            select(Workspace).where(Workspace.id == payload.workspace_id, Workspace.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not ws:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Workspace not found"})

    niche = Niche(
        tenant_id=ctx.tenant_id,
        workspace_id=ws.id,
        name=payload.name,
        industry=payload.industry,
        target_audience=payload.target_audience,
        seed_keywords=payload.seed_keywords,
        tone_preferences=payload.tone_preferences,
    )
    db.add(niche)
    await db.commit()
    return {"id": niche.id, "name": niche.name, "industry": niche.industry, "workspace_id": niche.workspace_id}


@router.get("/campaigns")
async def list_campaigns(
    ctx: TenantContext = Depends(require_permission("campaign:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(Campaign).where(Campaign.tenant_id == ctx.tenant_id).order_by(Campaign.created_at.desc()))
    ).scalars().all()
    return [
        {
            "id": c.id,
            "workspace_id": c.workspace_id,
            "niche_id": c.niche_id,
            "name": c.name,
            "objective": c.objective,
            "target_format": c.target_format,
            "target_platforms": c.target_platforms,
            "language": c.language,
            "status": c.status,
            "created_at": c.created_at,
        }
        for c in rows
    ]


@router.post("/campaigns", status_code=status.HTTP_201_CREATED)
async def create_campaign(
    payload: CampaignCreate,
    ctx: TenantContext = Depends(require_permission("campaign:write")),
    db: AsyncSession = Depends(get_db),
):
    ws = (
        await db.execute(
            select(Workspace).where(Workspace.id == payload.workspace_id, Workspace.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    niche = (
        await db.execute(select(Niche).where(Niche.id == payload.niche_id, Niche.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    if not ws or not niche:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Workspace or Niche not found"})

    camp = Campaign(
        tenant_id=ctx.tenant_id,
        workspace_id=ws.id,
        niche_id=niche.id,
        created_by_user_id=ctx.user_id,
        name=payload.name,
        objective=payload.objective,
        target_format=payload.target_format,
        target_platforms=payload.target_platforms,
        language=payload.language,
        status="draft",
    )
    db.add(camp)
    await db.commit()
    return {"id": camp.id, "name": camp.name, "status": camp.status, "target_format": camp.target_format}


@router.post("/campaigns/{campaign_id}/workflow/start")
async def start_workflow(
    campaign_id: str,
    payload: WorkflowStartRequest,
    ctx: TenantContext = Depends(require_permission("agent:run")),
    db: AsyncSession = Depends(get_db),
):
    camp = (
        await db.execute(select(Campaign).where(Campaign.id == campaign_id, Campaign.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    if not camp:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Campaign not found"})

    if payload.run_async:
        task = run_workflow_async.delay(ctx.tenant_id, camp.id, ctx.user_id, payload.video_provider)
        return {"queued": True, "task_id": task.id}

    run = await start_campaign_workflow(
        db, tenant_id=ctx.tenant_id, campaign=camp, user_id=ctx.user_id, video_provider=payload.video_provider
    )
    return {
        "workflow_run_id": run.id,
        "status": run.status,
        "current_node": run.current_node,
        "last_error": run.last_error,
        "state_snapshot": run.state_snapshot,
    }


@router.get("/campaigns/{campaign_id}/workflow/status")
async def get_workflow_status(
    campaign_id: str,
    ctx: TenantContext = Depends(require_permission("campaign:read")),
    db: AsyncSession = Depends(get_db),
):
    runs = (
        await db.execute(
            select(WorkflowRun)
            .where(WorkflowRun.campaign_id == campaign_id, WorkflowRun.tenant_id == ctx.tenant_id)
            .order_by(WorkflowRun.created_at.desc())
        )
    ).scalars().all()
    if not runs:
        return {"runs": [], "logs": []}
    latest = runs[0]
    logs = (
        await db.execute(
            select(AgentExecutionLog)
            .where(AgentExecutionLog.workflow_run_id == latest.id, AgentExecutionLog.tenant_id == ctx.tenant_id)
            .order_by(AgentExecutionLog.created_at.asc())
        )
    ).scalars().all()
    return {
        "latest_run": {
            "id": latest.id,
            "status": latest.status,
            "current_node": latest.current_node,
            "last_error": latest.last_error,
            "state_snapshot": latest.state_snapshot,
        },
        "logs": [
            {
                "agent_name": l.agent_name,
                "action": l.action,
                "status": l.status,
                "duration_ms": l.duration_ms,
                "error_detail": l.error_detail,
                "created_at": l.created_at,
            }
            for l in logs
        ],
    }


@router.post("/campaigns/{campaign_id}/workflow/resume")
async def resume_workflow(
    campaign_id: str,
    payload: WorkflowResumeRequest,
    ctx: TenantContext = Depends(require_permission("agent:run")),
    db: AsyncSession = Depends(get_db),
):
    camp = (
        await db.execute(select(Campaign).where(Campaign.id == campaign_id, Campaign.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    run = (
        await db.execute(
            select(WorkflowRun)
            .where(WorkflowRun.campaign_id == campaign_id, WorkflowRun.tenant_id == ctx.tenant_id)
            .order_by(WorkflowRun.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if not camp or not run:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Workflow run not found"})

    resume_data = {}
    if payload.selected_topic_id:
        resume_data["selected_topic_id"] = payload.selected_topic_id
    if payload.decision:
        resume_data["decision"] = payload.decision
        resume_data["notes"] = payload.notes

    updated = await resume_campaign_workflow(
        db, tenant_id=ctx.tenant_id, run=run, campaign=camp, resume_payload=resume_data
    )
    return {
        "workflow_run_id": updated.id,
        "status": updated.status,
        "current_node": updated.current_node,
        "state_snapshot": updated.state_snapshot,
        "last_error": updated.last_error,
    }
