from typing import Any, Dict, List, Optional, TypedDict
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import db_session_context
from app.models.media import EditedVideo, GeneratedVideo, Script
from app.models.orchestration import AgentExecutionLog, WorkflowRun
from app.models.publishing import ApprovalRequest, SocialMediaAccount
from app.models.research import Competitor, ResearchTopic
from app.models.workspace import Campaign, Niche
from app.services.agents.competitor import run_competitor_analysis
from app.services.agents.publisher import create_approval_request, schedule_and_maybe_publish
from app.services.agents.researcher import run_viral_topic_researcher
from app.services.agents.video_editor import run_automated_video_editor
from app.services.agents.video_generator import (
    generate_script_with_agent,
    generate_video_with_agent,
)


class ContentPipelineState(TypedDict, total=False):
    tenant_id: str
    workspace_id: str
    campaign_id: str
    niche_id: str
    initiated_by_user_id: str
    workflow_run_id: str
    target_format: str
    target_platforms: List[str]
    language: str
    video_provider: str
    aspect_ratio: str

    researched_topic_ids: List[str]
    competitor_report_ids: List[str]
    selected_topic_id: str
    script_id: str
    generated_video_id: str
    edited_video_id: str
    approval_request_id: str
    approval_decision: str
    revision_notes: str
    published_schedule_ids: List[str]
    current_node: str
    error: str


_GRAPH_CHECKPOINTER = MemorySaver()


async def _node_researcher(state: ContentPipelineState) -> Dict[str, Any]:
    tenant_id = state["tenant_id"]
    async with db_session_context(tenant_id) as db:
        niche = (
            await db.execute(select(Niche).where(Niche.id == state["niche_id"], Niche.tenant_id == tenant_id))
        ).scalar_one()
        topics = await run_viral_topic_researcher(
            db,
            tenant_id=tenant_id,
            workspace_id=state["workspace_id"],
            niche=niche,
            campaign_id=state["campaign_id"],
            workflow_run_id=state["workflow_run_id"],
        )
        return {
            "researched_topic_ids": [t.id for t in topics],
            "current_node": "competitor_analyst",
        }


async def _node_competitor(state: ContentPipelineState) -> Dict[str, Any]:
    tenant_id = state["tenant_id"]
    async with db_session_context(tenant_id) as db:
        comps = (
            await db.execute(
                select(Competitor).where(
                    Competitor.tenant_id == tenant_id,
                    Competitor.niche_id == state["niche_id"],
                )
            )
        ).scalars().all()
        report_ids: List[str] = []
        for comp in comps[:3]:
            rep = await run_competitor_analysis(
                db,
                tenant_id=tenant_id,
                competitor=comp,
                campaign_id=state["campaign_id"],
                workflow_run_id=state["workflow_run_id"],
            )
            report_ids.append(rep.id)
        return {"competitor_report_ids": report_ids, "current_node": "topic_selection_gate"}


def _node_topic_gate(state: ContentPipelineState) -> Dict[str, Any]:
    """HITL Interrupt 1: Wait for client to select one of the researched topics."""
    if state.get("selected_topic_id"):
        return {"current_node": "video_generator"}
    decision = interrupt(
        {
            "gate": "topic_selection",
            "campaign_id": state["campaign_id"],
            "researched_topic_ids": state.get("researched_topic_ids", []),
        }
    )
    return {
        "selected_topic_id": decision["selected_topic_id"],
        "current_node": "video_generator",
    }


async def _node_video_generator(state: ContentPipelineState) -> Dict[str, Any]:
    tenant_id = state["tenant_id"]
    async with db_session_context(tenant_id) as db:
        topic = (
            await db.execute(
                select(ResearchTopic).where(
                    ResearchTopic.id == state["selected_topic_id"],
                    ResearchTopic.tenant_id == tenant_id,
                )
            )
        ).scalar_one()
        topic.is_selected = True
        platforms = state.get("target_platforms") or ["youtube_shorts"]
        fmt = state.get("target_format", "short_form")
        aspect = state.get("aspect_ratio") or ("9:16" if fmt == "short_form" else "16:9")

        script = await generate_script_with_agent(
            db,
            tenant_id=tenant_id,
            workspace_id=state["workspace_id"],
            title=topic.title,
            topic_summary=f"{topic.description}\nTrend Evidence: {topic.trend_evidence}",
            target_format=fmt,
            platform=platforms[0],
            language=state.get("language", "en"),
            campaign_id=state["campaign_id"],
            topic_id=topic.id,
            workflow_run_id=state["workflow_run_id"],
            revision_notes=state.get("revision_notes", ""),
        )
        gen_video = await generate_video_with_agent(
            db,
            tenant_id=tenant_id,
            script=script,
            video_format=fmt,
            aspect_ratio=aspect,
            target_platform=platforms[0],
            provider=state.get("video_provider", "ffmpeg_storyboard"),
            duration_seconds=15.0 if fmt == "short_form" else 60.0,
            workflow_run_id=state["workflow_run_id"],
        )
        return {
            "script_id": script.id,
            "generated_video_id": gen_video.id,
            "current_node": "video_editor",
        }


async def _node_video_editor(state: ContentPipelineState) -> Dict[str, Any]:
    tenant_id = state["tenant_id"]
    async with db_session_context(tenant_id) as db:
        gen_vid = (
            await db.execute(
                select(GeneratedVideo).where(
                    GeneratedVideo.id == state["generated_video_id"],
                    GeneratedVideo.tenant_id == tenant_id,
                )
            )
        ).scalar_one()
        script = (
            await db.execute(
                select(Script).where(Script.id == state["script_id"], Script.tenant_id == tenant_id)
            )
        ).scalar_one()
        edited = await run_automated_video_editor(
            db,
            tenant_id=tenant_id,
            generated_video=gen_vid,
            script=script,
            export_platform=gen_vid.target_platform,
            aspect_ratio=gen_vid.aspect_ratio,
            workflow_run_id=state["workflow_run_id"],
        )
        approval = await create_approval_request(
            db,
            tenant_id=tenant_id,
            edited_video=edited,
            requested_by_user_id=state["initiated_by_user_id"],
            target_platforms=state.get("target_platforms") or [gen_vid.target_platform],
            caption_preview=script.captions_and_hashtags.get("caption", script.hook),
            hashtags_preview=script.captions_and_hashtags.get("hashtags", []),
        )
        return {
            "edited_video_id": edited.id,
            "approval_request_id": approval.id,
            "current_node": "approval_gate",
        }


def _node_approval_gate(state: ContentPipelineState) -> Dict[str, Any]:
    """HITL Interrupt 2: Human approval gate before any social publishing."""
    decision = interrupt(
        {
            "gate": "human_approval",
            "approval_request_id": state["approval_request_id"],
            "edited_video_id": state["edited_video_id"],
        }
    )
    return {
        "approval_decision": decision["decision"],
        "revision_notes": decision.get("notes", ""),
        "current_node": "publisher" if decision["decision"] == "approved" else decision["decision"],
    }


def _route_after_approval(state: ContentPipelineState) -> str:
    dec = state.get("approval_decision", "rejected")
    if dec == "approved":
        return "publisher"
    if dec == "edit_requested":
        return "video_editor"
    if dec == "regeneration_requested":
        return "video_generator"
    return END


async def _node_publisher(state: ContentPipelineState) -> Dict[str, Any]:
    tenant_id = state["tenant_id"]
    async with db_session_context(tenant_id) as db:
        edited = (
            await db.execute(
                select(EditedVideo).where(
                    EditedVideo.id == state["edited_video_id"], EditedVideo.tenant_id == tenant_id
                )
            )
        ).scalar_one()
        approval = (
            await db.execute(
                select(ApprovalRequest).where(
                    ApprovalRequest.id == state["approval_request_id"],
                    ApprovalRequest.tenant_id == tenant_id,
                )
            )
        ).scalar_one()
        script = (
            await db.execute(
                select(Script).where(Script.id == state["script_id"], Script.tenant_id == tenant_id)
            )
        ).scalar_one()
        accounts = (
            await db.execute(
                select(SocialMediaAccount).where(SocialMediaAccount.tenant_id == tenant_id)
            )
        ).scalars().all()
        acct_by_platform = {a.platform: a for a in accounts}

        schedule_ids: List[str] = []
        for platform in approval.target_platforms or ["youtube"]:
            norm_platform = "youtube" if "youtube" in platform else platform
            account = acct_by_platform.get(norm_platform)
            sched = await schedule_and_maybe_publish(
                db,
                tenant_id=tenant_id,
                edited_video=edited,
                approval=approval,
                platform=norm_platform,
                publish_mode="immediate" if account else "manual_handoff",
                title=script.title,
                caption=approval.caption_preview,
                hashtags=approval.hashtags_preview,
                social_account=account,
            )
            schedule_ids.append(sched.id)

        db.add(
            AgentExecutionLog(
                tenant_id=tenant_id,
                workflow_run_id=state["workflow_run_id"],
                agent_name="publisher_agent",
                action="publish_approved_content",
                status="succeeded",
                input_summary={"approval_request_id": approval.id},
                output_summary={"schedule_ids": schedule_ids},
            )
        )
        await db.commit()
        return {"published_schedule_ids": schedule_ids, "current_node": "completed"}


def build_content_pipeline_graph():
    builder = StateGraph(ContentPipelineState)
    builder.add_node("researcher", _node_researcher)
    builder.add_node("competitor_analyst", _node_competitor)
    builder.add_node("topic_gate", _node_topic_gate)
    builder.add_node("video_generator", _node_video_generator)
    builder.add_node("video_editor", _node_video_editor)
    builder.add_node("approval_gate", _node_approval_gate)
    builder.add_node("publisher", _node_publisher)

    builder.add_edge(START, "researcher")
    builder.add_edge("researcher", "competitor_analyst")
    builder.add_edge("competitor_analyst", "topic_gate")
    builder.add_edge("topic_gate", "video_generator")
    builder.add_edge("video_generator", "video_editor")
    builder.add_edge("video_editor", "approval_gate")
    builder.add_conditional_edges(
        "approval_gate",
        _route_after_approval,
        {
            "publisher": "publisher",
            "video_editor": "video_editor",
            "video_generator": "video_generator",
            END: END,
        },
    )
    builder.add_edge("publisher", END)
    return builder.compile(checkpointer=_GRAPH_CHECKPOINTER)


content_pipeline_graph = build_content_pipeline_graph()


async def start_campaign_workflow(
    db: AsyncSession,
    *,
    tenant_id: str,
    campaign: Campaign,
    user_id: str,
    video_provider: str = "ffmpeg_storyboard",
) -> WorkflowRun:
    run = WorkflowRun(
        tenant_id=tenant_id,
        campaign_id=campaign.id,
        thread_id=f"{tenant_id}:{campaign.id}:{len(campaign.id)}:{campaign.updated_at.timestamp() if campaign.updated_at else 1}",
        status="running",
        current_node="researcher",
    )
    db.add(run)
    await db.flush()
    run.thread_id = f"{tenant_id}:{run.id}"

    initial_state: ContentPipelineState = {
        "tenant_id": tenant_id,
        "workspace_id": campaign.workspace_id,
        "campaign_id": campaign.id,
        "niche_id": campaign.niche_id,
        "initiated_by_user_id": user_id,
        "workflow_run_id": run.id,
        "target_format": campaign.target_format,
        "target_platforms": campaign.target_platforms or ["youtube_shorts"],
        "language": campaign.language,
        "video_provider": video_provider,
        "aspect_ratio": "9:16" if campaign.target_format == "short_form" else "16:9",
        "current_node": "researcher",
    }
    await db.commit()

    config = {"configurable": {"thread_id": run.thread_id}}
    try:
        result = await content_pipeline_graph.ainvoke(initial_state, config=config)
        await _sync_workflow_run_from_graph(db, run, campaign, config, result)
    except Exception as exc:
        run.status = "failed"
        run.last_error = str(exc)
        campaign.status = "failed"
        await db.commit()
    return run


async def resume_campaign_workflow(
    db: AsyncSession,
    *,
    tenant_id: str,
    run: WorkflowRun,
    campaign: Campaign,
    resume_payload: Dict[str, Any],
) -> WorkflowRun:
    config = {"configurable": {"thread_id": run.thread_id}}
    try:
        result = await content_pipeline_graph.ainvoke(Command(resume=resume_payload), config=config)
        await _sync_workflow_run_from_graph(db, run, campaign, config, result)
    except Exception as exc:
        run.status = "failed"
        run.last_error = str(exc)
        campaign.status = "failed"
        await db.commit()
    return run


async def _sync_workflow_run_from_graph(
    db: AsyncSession,
    run: WorkflowRun,
    campaign: Campaign,
    config: Dict[str, Any],
    result: Dict[str, Any],
) -> None:
    snap = content_pipeline_graph.get_state(config)
    interrupts = []
    for task in getattr(snap, "tasks", []) or []:
        for intr in getattr(task, "interrupts", []) or []:
            interrupts.append(intr.value)

    state_vals = dict(snap.values or result or {})
    run.state_snapshot = state_vals
    run.current_node = state_vals.get("current_node", run.current_node)
    if interrupts:
        gate = interrupts[0].get("gate", "topic_selection")
        run.status = "interrupted_topic" if gate == "topic_selection" else "interrupted_approval"
        campaign.status = "awaiting_topic" if gate == "topic_selection" else "awaiting_approval"
    else:
        run.status = "completed"
        campaign.status = "completed"
    await db.commit()
