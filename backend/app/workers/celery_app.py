"""Celery application for distributed background AI commentary, summaries, and notifications."""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "wicketiq",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)


@celery_app.task(name="wicketiq.generate_commentary")
def generate_commentary_task(ball_data: dict) -> dict:
    """Celery task wrapper for grounded AI commentary generation."""
    from app.services.ai_service import build_grounded_ball_commentary

    text, provider = build_grounded_ball_commentary(ball_data)
    return {"seq": ball_data.get("seq"), "text": text, "provider": provider}
