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
)
app.conf.update(
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    # A message whose worker was killed goes back to the queue.
    task_reject_on_worker_lost=True,
    result_expires=7 * 24 * 3600,
    broker_transport_options={'socket_connect_timeout': 2, 'visibility_timeout': 7200},
    result_backend_transport_options={'retry_policy': {'max_retries': 0}},
    redis_socket_connect_timeout=2,
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
)

logger = logging.getLogger(__name__)
# Waits before each new attempt: 10, 20 and 40 seconds.
RETRY_BASE_SECONDS = float(os.environ.get('TASK_RETRY_BASE_SECONDS', '10'))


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
                insert into reporting.async_dead_letters (task_id, attempt_number, error_message)
                values (:task_id, :attempt_number, :error_message)
            """), {'task_id': task_id, 'attempt_number': attempt_number, 'error_message': error_message})
    finally:
        engine.dispose()


@app.task(
    bind=True,
    name='services.celery_app.run_weekly_business_performance',
    max_retries=3,
    soft_time_limit=1800,
    time_limit=1860,
)
def run_weekly_business_performance(self, target_week_start: str | None = None) -> dict:
    """Run the weekly pipeline for the week of that date, or for the last full week.

    The message only has the date: the pipeline reads its own data.
    """
    started = monotonic()
    attempt = self.request.retries + 1

    def log(level: int, status: str, error: Exception | None = None) -> None:
        logger.log(
            level, 'task_id=%s attempt=%s status=%s duration_seconds=%.3f error=%s',
            self.request.id, attempt, status, monotonic() - started, error,
        )

    try:
        from data.pipelines.pipeline import weekly_business_performance

        result = weekly_business_performance(date.fromisoformat(target_week_start) if target_week_start else None)
        if result['status'] != 'COMPLETED':
            raise RuntimeError(result['captured_errors'] or 'The weekly pipeline failed')
    except Exception as error:
        if self.request.retries < self.max_retries:
            log(logging.WARNING, 'retry', error)
            raise self.retry(exc=error, countdown=RETRY_BASE_SECONDS * 2 ** self.request.retries)
        log(logging.ERROR, 'failure', error)
        try:
            persist_dead_letter(str(self.request.id), attempt, f'{type(error).__name__}: {error}')
        except Exception:
            # The database may be the reason of the failure: the original error must not be lost.
            logger.exception('task_id=%s could not be saved in reporting.async_dead_letters', self.request.id)
        raise
    log(logging.INFO, 'success')
    return result
