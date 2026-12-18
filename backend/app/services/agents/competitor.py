import time
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.orchestration import AgentExecutionLog
from app.models.research import Competitor, CompetitorReport
from app.services.billing_service import (
    CREDIT_RATE_CARD,
    commit_reserved_credits,
    release_reserved_credits,
    reserve_credits,
)
from app.services.providers.competitor import competitor_client
from app.services.providers.llm import llm_router


async def run_competitor_analysis(
    db: AsyncSession,
    *,
    tenant_id: str,
    competitor: Competitor,
    campaign_id: Optional[str] = None,
    workflow_run_id: Optional[str] = None,
) -> CompetitorReport:
    """
    Agent 2: Analyzes public competitor channels/URLs without bypassing auth or fabricating metrics.
    """
    started = time.perf_counter()
    credit_cost = CREDIT_RATE_CARD["competitor_analysis"]
    await reserve_credits(
        db, tenant_id, "competitor_analysis", credit_cost, provider_name="competitor+llm", reference_id=competitor.id
    )

    try:
        public_data = await competitor_client.fetch_public_profile_data(
            db=db,
            tenant_id=tenant_id,
            platform=competitor.platform,
            profile_url=competitor.profile_url,
        )

        system_prompt = (
            "You are Agent 2 (Competitor Analysis Agent). Analyze ONLY the provided public competitor data. "
            "Never invent or fabricate engagement statistics. If engagement metrics are marked unavailable, keep them as reported. "
            "Return JSON with keys: common_themes (list), popular_formats (list), hooks_and_captions (list), "
            "content_gaps (list), differentiated_ideas (list), summary (string)."
        )
        user_prompt = (
            f"Competitor Name: {competitor.name}\n"
            f"Platform: {competitor.platform}\n"
            f"URL: {competitor.profile_url}\n"
            f"Publicly Collected Metadata:\n{public_data}"
        )
        llm_res = await llm_router.complete_json(
            db=db, tenant_id=tenant_id, system_prompt=system_prompt, user_prompt=user_prompt
        )
        d = llm_res["data"]

        report = CompetitorReport(
            tenant_id=tenant_id,
            competitor_id=competitor.id,
            campaign_id=campaign_id,
            common_themes=list(d.get("common_themes", [])),
            popular_formats=list(d.get("popular_formats", [])),
            hooks_and_captions=list(d.get("hooks_and_captions", [])),
            engagement_metrics=public_data.get("engagement_metrics", {}),
            content_gaps=list(d.get("content_gaps", [])),
            differentiated_ideas=list(d.get("differentiated_ideas", [])),
            summary=str(d.get("summary", "")),
            data_source=str(public_data.get("data_source", "public_api")),
        )
        db.add(report)
        await commit_reserved_credits(
            db, tenant_id, credit_cost, "competitor_analysis", provider_name=llm_res["provider"], reference_id=competitor.id
        )
        db.add(
            AgentExecutionLog(
                tenant_id=tenant_id,
                workflow_run_id=workflow_run_id,
                agent_name="competitor_analysis_agent",
                action="analyze_competitor",
                status="succeeded",
                duration_ms=int((time.perf_counter() - started) * 1000),
                input_summary={"competitor_id": competitor.id, "platform": competitor.platform},
                output_summary={"data_source": report.data_source},
            )
        )
        await db.commit()
        return report
    except Exception as exc:
        await release_reserved_credits(db, tenant_id, credit_cost, "competitor_analysis", reference_id=competitor.id)
        db.add(
            AgentExecutionLog(
                tenant_id=tenant_id,
                workflow_run_id=workflow_run_id,
                agent_name="competitor_analysis_agent",
                action="analyze_competitor",
                status="failed",
                duration_ms=int((time.perf_counter() - started) * 1000),
                input_summary={"competitor_id": competitor.id},
                output_summary={},
                error_detail=str(exc),
            )
        )
        await db.commit()
        raise
