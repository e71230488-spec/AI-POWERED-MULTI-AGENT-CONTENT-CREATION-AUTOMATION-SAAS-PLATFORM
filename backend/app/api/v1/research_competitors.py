from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.tenant import TenantContext, require_permission
from app.models.research import Competitor, CompetitorReport, ResearchSource, ResearchTopic
from app.models.workspace import Niche, Workspace
from app.schemas import CompetitorCreate, TopicDiscoverRequest
from app.services.agents.competitor import run_competitor_analysis
from app.services.agents.researcher import run_viral_topic_researcher

router = APIRouter(tags=["Research & Competitors"])


@router.post("/research/topics/discover")
async def discover_topics(
    payload: TopicDiscoverRequest,
    ctx: TenantContext = Depends(require_permission("agent:run")),
    db: AsyncSession = Depends(get_db),
):
    niche = (
        await db.execute(select(Niche).where(Niche.id == payload.niche_id, Niche.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    if not niche:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Niche not found"})

    topics = await run_viral_topic_researcher(
        db,
        tenant_id=ctx.tenant_id,
        workspace_id=niche.workspace_id,
        niche=niche,
        campaign_id=payload.campaign_id,
        custom_focus=payload.custom_focus,
    )
    return {
        "discovered": len(topics),
        "topics": [
            {
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "opportunity_score": t.opportunity_score,
                "suggested_format": t.suggested_format,
                "search_keywords": t.search_keywords,
                "suggested_hashtags": t.suggested_hashtags,
            }
            for t in topics
        ],
    }


@router.get("/research/topics")
async def list_topics(
    ctx: TenantContext = Depends(require_permission("campaign:read")),
    db: AsyncSession = Depends(get_db),
):
    topics = (
        await db.execute(
            select(ResearchTopic)
            .where(ResearchTopic.tenant_id == ctx.tenant_id)
            .order_by(ResearchTopic.created_at.desc())
        )
    ).scalars().all()
    results = []
    for t in topics:
        srcs = (
            await db.execute(
                select(ResearchSource).where(ResearchSource.topic_id == t.id, ResearchSource.tenant_id == ctx.tenant_id)
            )
        ).scalars().all()
        results.append(
            {
                "id": t.id,
                "niche_id": t.niche_id,
                "campaign_id": t.campaign_id,
                "title": t.title,
                "description": t.description,
                "target_audience": t.target_audience,
                "search_keywords": t.search_keywords,
                "suggested_hashtags": t.suggested_hashtags,
                "trend_evidence": t.trend_evidence,
                "opportunity_score": t.opportunity_score,
                "suggested_format": t.suggested_format,
                "provider_used": t.provider_used,
                "is_selected": t.is_selected,
                "sources": [{"source_name": s.source_name, "title": s.title, "url": s.url} for s in srcs],
            }
        )
    return results


@router.post("/research/topics/{topic_id}/select")
async def select_topic(
    topic_id: str,
    ctx: TenantContext = Depends(require_permission("campaign:write")),
    db: AsyncSession = Depends(get_db),
):
    topic = (
        await db.execute(
            select(ResearchTopic).where(ResearchTopic.id == topic_id, ResearchTopic.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Research topic not found"})
    topic.is_selected = True
    await db.commit()
    return {"id": topic.id, "is_selected": True}


@router.get("/competitors")
async def list_competitors(
    ctx: TenantContext = Depends(require_permission("campaign:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(Competitor).where(Competitor.tenant_id == ctx.tenant_id).order_by(Competitor.created_at.desc()))
    ).scalars().all()
    return [
        {
            "id": c.id,
            "workspace_id": c.workspace_id,
            "niche_id": c.niche_id,
            "name": c.name,
            "platform": c.platform,
            "profile_url": c.profile_url,
            "notes": c.notes,
        }
        for c in rows
    ]


@router.post("/competitors", status_code=status.HTTP_201_CREATED)
async def create_competitor(
    payload: CompetitorCreate,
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

    comp = Competitor(
        tenant_id=ctx.tenant_id,
        workspace_id=ws.id,
        niche_id=niche.id,
        name=payload.name,
        platform=payload.platform,
        profile_url=payload.profile_url,
        notes=payload.notes,
    )
    db.add(comp)
    await db.commit()
    return {"id": comp.id, "name": comp.name, "platform": comp.platform, "profile_url": comp.profile_url}


@router.post("/competitors/{competitor_id}/analyze")
async def analyze_competitor(
    competitor_id: str,
    ctx: TenantContext = Depends(require_permission("agent:run")),
    db: AsyncSession = Depends(get_db),
):
    comp = (
        await db.execute(
            select(Competitor).where(Competitor.id == competitor_id, Competitor.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not comp:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Competitor not found"})

    rep = await run_competitor_analysis(db, tenant_id=ctx.tenant_id, competitor=comp)
    return {
        "report_id": rep.id,
        "competitor_id": comp.id,
        "common_themes": rep.common_themes,
        "popular_formats": rep.popular_formats,
        "hooks_and_captions": rep.hooks_and_captions,
        "engagement_metrics": rep.engagement_metrics,
        "content_gaps": rep.content_gaps,
        "differentiated_ideas": rep.differentiated_ideas,
        "summary": rep.summary,
        "data_source": rep.data_source,
    }


@router.get("/competitors/reports")
async def list_competitor_reports(
    ctx: TenantContext = Depends(require_permission("campaign:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(CompetitorReport)
            .where(CompetitorReport.tenant_id == ctx.tenant_id)
            .order_by(CompetitorReport.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": r.id,
            "competitor_id": r.competitor_id,
            "common_themes": r.common_themes,
            "popular_formats": r.popular_formats,
            "hooks_and_captions": r.hooks_and_captions,
            "engagement_metrics": r.engagement_metrics,
            "content_gaps": r.content_gaps,
            "differentiated_ideas": r.differentiated_ideas,
            "summary": r.summary,
            "data_source": r.data_source,
            "created_at": r.created_at,
        }
        for r in rows
    ]
