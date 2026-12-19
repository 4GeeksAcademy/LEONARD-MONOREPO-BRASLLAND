"""Celery application configured from the shared Redis broker URL."""

import os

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
)
