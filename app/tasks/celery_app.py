"""
Celery Application Configuration
"""

from celery import Celery
from app.config import settings

celery_app = Celery(
    "proposal_engine",
    broker=settings.REDIS_CELERY_BROKER,
    backend=settings.REDIS_CELERY_RESULT,
    include=[
        "app.tasks.proposal_tasks",
        "app.tasks.email_tasks",
        "app.tasks.analytics_tasks",
        "app.tasks.reminder_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_soft_time_limit=settings.CELERY_TASK_SOFT_TIME_LIMIT,
    task_time_limit=settings.CELERY_TASK_HARD_TIME_LIMIT,
    worker_concurrency=settings.CELERY_WORKER_CONCURRENCY,
    task_routes={
        "app.tasks.proposal_tasks.generate_proposal_task": {"queue": "ai_tasks"},
        "app.tasks.email_tasks.*": {"queue": "email_tasks"},
        "app.tasks.analytics_tasks.*": {"queue": "default"},
        "app.tasks.reminder_tasks.*": {"queue": "default"},
    },
    beat_schedule={
        "aggregate-daily-analytics": {
            "task": "app.tasks.analytics_tasks.aggregate_daily_analytics",
            "schedule": 86400.0,  # once per day at midnight
            "options": {"queue": "default"},
        },
        "check-expired-proposals": {
            "task": "app.tasks.reminder_tasks.check_expired_proposals",
            "schedule": 3600.0,  # hourly
            "options": {"queue": "default"},
        },
        "send-follow-up-reminders": {
            "task": "app.tasks.reminder_tasks.send_follow_up_reminders",
            "schedule": 3600.0,  # hourly
            "options": {"queue": "default"},
        },
    },
    result_expires=3600,
)
