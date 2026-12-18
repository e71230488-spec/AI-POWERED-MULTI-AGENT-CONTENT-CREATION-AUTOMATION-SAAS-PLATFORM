import asyncio
from sqlalchemy import select

from app.core.database import db_session_context
from app.models.media import EditedVideo, GeneratedVideo, Script
from app.models.publishing import PublishingSchedule, SocialMediaAccount
from app.models.workspace import Campaign
from app.services.agents.publisher import execute_publish_job
from app.services.agents.video_editor import run_automated_video_editor
from app.services.langgraph_workflow import start_campaign_workflow
from app.workers.celery_app import celery_app


@celery_app.task(bind=True, max_retries=3, default_retry_delay=30)
def run_workflow_async(self, tenant_id: str, campaign_id: str, user_id: str, video_provider: str = "ffmpeg_storyboard"):
    async def _run():
        async with db_session_context(tenant_id) as db:
            campaign = (
                await db.execute(
                    select(Campaign).where(Campaign.id == campaign_id, Campaign.tenant_id == tenant_id)
                )
            ).scalar_one()
            run = await start_campaign_workflow(
                db, tenant_id=tenant_id, campaign=campaign, user_id=user_id, video_provider=video_provider
            )
            return {"workflow_run_id": run.id, "status": run.status}

    return asyncio.run(_run())


@celery_app.task(bind=True, max_retries=2, default_retry_delay=20)
def process_video_async(self, tenant_id: str, generated_video_id: str, aspect_ratio: str = "9:16"):
    async def _run():
        async with db_session_context(tenant_id) as db:
            gv = (
                await db.execute(
                    select(GeneratedVideo).where(
                        GeneratedVideo.id == generated_video_id, GeneratedVideo.tenant_id == tenant_id
                    )
                )
            ).scalar_one()
            script = (
                await db.execute(select(Script).where(Script.id == gv.script_id, Script.tenant_id == tenant_id))
            ).scalar_one()
            edited = await run_automated_video_editor(
                db, tenant_id=tenant_id, generated_video=gv, script=script, aspect_ratio=aspect_ratio
            )
            return {"edited_video_id": edited.id, "status": edited.status}

    return asyncio.run(_run())


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def execute_scheduled_publish_async(self, tenant_id: str, schedule_id: str):
    async def _run():
        async with db_session_context(tenant_id) as db:
            sched = (
                await db.execute(
                    select(PublishingSchedule).where(
                        PublishingSchedule.id == schedule_id, PublishingSchedule.tenant_id == tenant_id
                    )
                )
            ).scalar_one()
            if sched.status == "published":
                return {"schedule_id": sched.id, "status": "already_published"}
            account = (
                await db.execute(
                    select(SocialMediaAccount).where(
                        SocialMediaAccount.id == sched.social_account_id,
                        SocialMediaAccount.tenant_id == tenant_id,
                    )
                )
            ).scalar_one()
            edited = (
                await db.execute(
                    select(EditedVideo).where(
                        EditedVideo.id == sched.edited_video_id, EditedVideo.tenant_id == tenant_id
                    )
                )
            ).scalar_one()
            hist = await execute_publish_job(
                db, tenant_id=tenant_id, schedule=sched, account=account, edited_video=edited
            )
            await db.commit()
            return {"schedule_id": sched.id, "status": hist.status}

    return asyncio.run(_run())
