from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery(
    "flmap",
    broker=settings.tasks_redis_url,
    backend=settings.tasks_redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
)

# Schedules (MVP defaults)
celery_app.conf.beat_schedule = {
    "refresh-mdc-weekly": {
        "task": "app.worker.tasks.refresh_mdc_permits",
        "schedule": crontab(minute=0, hour=3, day_of_week="sun"),
    },
    "refresh-miami-weekly": {
        "task": "app.worker.tasks.refresh_miami_permits",
        "schedule": crontab(minute=0, hour=4, day_of_week="sun"),
    },
    "run-linking-nightly": {
        "task": "app.worker.tasks.run_linking",
        "schedule": crontab(minute=0, hour=2),
    },
    "recompute-scores-nightly": {
        "task": "app.worker.tasks.recompute_scores",
        "schedule": crontab(minute=30, hour=2),
    },
}
