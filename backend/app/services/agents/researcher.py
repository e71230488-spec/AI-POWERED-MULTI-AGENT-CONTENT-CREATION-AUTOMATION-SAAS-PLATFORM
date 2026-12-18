import time
from typing import Any, Dict, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.orchestration import AgentExecutionLog
from app.models.research import ResearchSource, ResearchTopic
from app.models.workspace import Niche
from app.services.billing_service import (
    CREDIT_RATE_CARD,
    commit_reserved_credits,
    release_reserved_credits,
    reserve_credits,
)
from app.services.providers.llm import llm_router
from app.services.providers.research import research_client


async def run_viral_topic_researcher(
    db: AsyncSession,
    *,
    tenant_id: str,
    workspace_id: str,
    niche: Niche,
    campaign_id: Optional[str] = None,
    workflow_run_id: Optional[str] = None,
    custom_focus: str = "",
) -> List[ResearchTopic]:
    """Agent 1: Discovers research-backed viral content opportunities with real source citations."""
    started = time.perf_counter()
    credit_cost = CREDIT_RATE_CARD["topic_research"]
    await reserve_credits(
        db, tenant_id, "topic_research", credit_cost, provider_name="research+llm", reference_id=campaign_id
    )

    try:
        query = f"{niche.name} {niche.industry} {' '.join(niche.seed_keywords[:4])} {custom_focus}".strip()
        signals = await research_client.gather_topic_signals(
            db=db, tenant_id=tenant_id, query=query, max_results=8
        )

        system_prompt = (
            "You are Agent 1 (Viral Topic Researcher) in an enterprise content agency. "
            "Given real retrieved search signals, synthesize 3 high-potential video topic opportunities. "
            "Only cite source_urls that appear in the provided signals. Return JSON with key 'topics': "
            "[{title, description, target_audience, search_keywords, suggested_hashtags, "
            "trend_evidence, opportunity_score (0-100), suggested_format ('short_form'|'long_form'), source_urls: []}]."
        )
        user_prompt = (
            f"Niche: {niche.name} ({niche.industry})\n"
            f"Audience: {niche.target_audience}\n"
            f"Seed Keywords: {niche.seed_keywords}\n"
            f"Retrieved Live Signals:\n{signals['sources']}"
        )

        llm_res = await llm_router.complete_json(
            db=db, tenant_id=tenant_id, system_prompt=system_prompt, user_prompt=user_prompt
        )
        topics_payload = llm_res["data"].get("topics", [])
        url_to_signal = {s["url"]: s for s in signals["sources"]}

        created_topics: List[ResearchTopic] = []
        for item in topics_payload[:5]:
            topic = ResearchTopic(
                tenant_id=tenant_id,
                workspace_id=workspace_id,
                niche_id=niche.id,
                campaign_id=campaign_id,
                title=str(item.get("title", "Untitled Topic"))[:300],
                description=str(item.get("description", "")),
                target_audience=str(item.get("target_audience", niche.target_audience)),
                search_keywords=list(item.get("search_keywords", []))[:10],
                suggested_hashtags=list(item.get("suggested_hashtags", []))[:10],
                trend_evidence=str(item.get("trend_evidence", "")),
                opportunity_score=float(item.get("opportunity_score", 75.0)),
                suggested_format=str(item.get("suggested_format", "short_form")),
                provider_used=f"{','.join(signals['providers_used'])}+{llm_res['provider']}",
            )
            db.add(topic)
            await db.flush()

            cited_urls = [u for u in item.get("source_urls", []) if u in url_to_signal] or [
                s["url"] for s in signals["sources"][:2]
            ]
            for url in cited_urls:
                sig = url_to_signal[url]
                db.add(
                    ResearchSource(
                        tenant_id=tenant_id,
                        topic_id=topic.id,
                        source_name=sig["source_name"],
                        title=sig["title"][:300],
                        url=sig["url"][:1000],
                        snippet=sig["snippet"],
                    )
                )
            created_topics.append(topic)

        await commit_reserved_credits(
            db, tenant_id, credit_cost, "topic_research", provider_name=llm_res["provider"], reference_id=campaign_id
        )
        db.add(
            AgentExecutionLog(
                tenant_id=tenant_id,
                workflow_run_id=workflow_run_id,
                agent_name="viral_topic_researcher",
                action="discover_topics",
                status="succeeded",
                duration_ms=int((time.perf_counter() - started) * 1000),
                input_summary={"niche_id": niche.id, "query": query},
                output_summary={"topics_created": len(created_topics)},
            )
        )
        await db.commit()
        return created_topics
    except Exception as exc:
        await release_reserved_credits(db, tenant_id, credit_cost, "topic_research", reference_id=campaign_id)
        db.add(
            AgentExecutionLog(
                tenant_id=tenant_id,
                workflow_run_id=workflow_run_id,
                agent_name="viral_topic_researcher",
                action="discover_topics",
                status="failed",
                duration_ms=int((time.perf_counter() - started) * 1000),
                input_summary={"niche_id": niche.id},
                output_summary={},
                error_detail=str(exc),
            )
        )
        await db.commit()
        raise
