from celery import Celery
from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "omnistudio_workers",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_routes={
        "app.workers.tasks.run_workflow_async": {"queue": "ai_agents"},
        "app.workers.tasks.process_video_async": {"queue": "video_processing"},
        "app.workers.tasks.execute_scheduled_publish_async": {"queue": "publishing"},
    },
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)
