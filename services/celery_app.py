"""Celery application configured from the shared Redis broker URL."""

from datetime import date
import logging
import os
from time import monotonic

from celery import Celery
from sqlalchemy import create_engine, text


redis_url = os.environ.get('REDIS_URL')
if not redis_url:
    raise RuntimeError('REDIS_URL must be configured for Celery')

app = Celery(
    'brasaland',
    broker=redis_url,
    backend=redis_url,
    include=[],
)
app.conf.update(
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
)

logger = logging.getLogger(__name__)


def persist_dead_letter(task_id: str, attempt_number: int, error_message: str) -> None:
    """Persist an exhausted task separately from orchestration and ETL runs."""
    database_url = os.environ.get('SUPABASE_DATABASE_URL')
    if not database_url:
        raise RuntimeError('SUPABASE_DATABASE_URL must be configured for the dead-letter queue')
    if database_url.startswith('postgresql://'):
        database_url = database_url.replace('postgresql://', 'postgresql+psycopg://', 1)
    elif database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql+psycopg://', 1)

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.begin() as connection:
            connection.execute(text("""
                insert into reporting.async_dead_letters
                  (task_id, attempt_number, error_message, failed_at)
                values
                  (:task_id, :attempt_number, :error_message, now())
            """), {
                'task_id': task_id,
                'attempt_number': attempt_number,
                'error_message': error_message,
            })
    finally:
        engine.dispose()


@app.task(
    bind=True,
    name='services.celery_app.run_weekly_business_performance',
    max_retries=3,
    soft_time_limit=1800,
    time_limit=1860,
)
def run_weekly_business_performance(self, target_week_start: str) -> dict:
    """Run the existing weekly ETL flow for the supplied ISO week date.

    The message carries only a date identifier; the pipeline fetches its own data.
    """
    started = monotonic()
    attempt = self.request.retries + 1
    try:
        week_start = date.fromisoformat(target_week_start)
        from data.pipelines.pipeline import weekly_business_performance

        result = weekly_business_performance(week_start)
        if result.get('status') != 'COMPLETED':
            raise RuntimeError(result.get('captured_errors') or 'Weekly pipeline failed')
        logger.info(
            'Celery task succeeded task_id=%s attempt=%s duration_seconds=%.3f',
            self.request.id,
            attempt,
            monotonic() - started,
        )
        return result
    except Exception as error:
        if self.request.retries >= self.max_retries:
            persist_dead_letter(
                str(self.request.id),
                attempt,
                f'{type(error).__name__}: {error}',
            )
            logger.exception(
                'Celery task failed task_id=%s attempt=%s duration_seconds=%.3f error=%s',
                self.request.id,
                attempt,
                monotonic() - started,
                error,
            )
            raise

        countdown = 2 ** (self.request.retries + 1)
        logger.warning(
            'Celery task retrying task_id=%s attempt=%s countdown_seconds=%s error=%s',
            self.request.id,
            attempt,
            countdown,
            error,
        )
        raise self.retry(exc=error, countdown=countdown, max_retries=3)
