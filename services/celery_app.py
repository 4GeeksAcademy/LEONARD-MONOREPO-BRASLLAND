"""Celery application configured from the shared Redis broker URL."""

from datetime import date
import logging
import os
from time import monotonic

from celery import Celery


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
