from celery import Celery
from app.config import settings

# Use memory:// broker for development (no external Redis required)
broker_url = getattr(settings, 'CELERY_BROKER_URL', 'memory://')
backend_url = getattr(settings, 'CELERY_RESULT_BACKEND', 'cache+memory://')

celery_app = Celery(
    "txn_pipeline",
    broker=broker_url if broker_url != "redis://localhost:6379/0" else "memory://",
    backend=backend_url if backend_url != "redis://localhost:6379/1" else "cache+memory://",
    include=["app.worker.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    worker_prefetch_multiplier=1,
)
