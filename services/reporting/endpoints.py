import os
from datetime import date
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlmodel import text

from services.reporting.models import (
    PipelineRunLatestResponse,
    PipelineRunTaskRequest,
    TaskAcceptedResponse,
    TaskStatusResponse,
    WeeklyLocationPerformanceItem,
    WeeklyLocationPerformanceResponse,
)


router = APIRouter(prefix='/reporting', tags=['Reporting'])
tasks_router = APIRouter(tags=['Tasks'])


def open_reporting_engine():
    from data.pipelines.pipeline import open_database_engine
    return open_database_engine()


@router.get('/weekly-location-performance', response_model=WeeklyLocationPerformanceResponse)
def weekly_location_performance(week_start: date | None = Query(default=None)):
    engine = open_reporting_engine()
    with engine.connect() as connection:
        if week_start is None:
            latest = connection.execute(text("""
                select max(week_start)
                from reporting.weekly_location_performance
            """)).scalar()
            if latest is None:
                return {'week_start': date.today(), 'locations': []}
            week_start = latest

        rows = connection.execute(text("""
            select location_id, country, total_purchase_cost, total_waste_cost,
                   waste_ratio, stockout_events_count, price_alert_events_count, currency
            from reporting.weekly_location_performance
            where week_start = :week_start
            order by location_id
        """), {'week_start': week_start}).mappings().all()

    return {
        'week_start': week_start,
        'locations': [WeeklyLocationPerformanceItem(**dict(row)) for row in rows],
    }


@router.get('/pipeline-runs/latest', response_model=PipelineRunLatestResponse)
def latest_pipeline_run():
    engine = open_reporting_engine()
    with engine.connect() as connection:
        row = connection.execute(text("""
            select run_id::text as run_id, started_at, ended_at, records_processed, status, captured_errors
            from reporting.pipeline_runs
            order by started_at desc
            limit 1
        """)).mappings().first()
    if row is None:
        raise HTTPException(404, 'No pipeline run has been recorded.')
    return dict(row)


# The queue needs REDIS_URL and the rest of the API does not, so the endpoints import it themselves.
# Loading it here when it is configured saves that time to the first request.
if os.environ.get('REDIS_URL'):
    import kombu.transport.redis  # noqa: F401
    from services.celery_app import app as queue_app
    queue_app.finalize()
    queue_app.backend
    queue_app.amqp.queues


@router.post('/pipeline-runs', response_model=TaskAcceptedResponse, status_code=202)
def trigger_pipeline_run(payload: PipelineRunTaskRequest | None = None) -> TaskAcceptedResponse:
    """Queue the weekly pipeline for a worker. Without week_start it processes the last full week."""
    from kombu.exceptions import OperationalError
    from redis.exceptions import RedisError
    from services.celery_app import run_weekly_business_performance

    week_start = payload.week_start.isoformat() if payload and payload.week_start else None
    try:
        # Without its own retries, so that a request does not wait for a queue that is down.
        task = run_weekly_business_performance.apply_async(args=[week_start], retry=False)
    except (OperationalError, RedisError, RuntimeError) as error:  # Celery uses RuntimeError if it never connected.
        raise HTTPException(503, 'The task queue is not available. Try again in a few minutes.') from error
    return TaskAcceptedResponse(task_id=task.id)


@tasks_router.get('/tasks/{task_id}', response_model=TaskStatusResponse)
def get_task_status(task_id: UUID) -> TaskStatusResponse:
    """Celery cannot tell a waiting task from an unknown one: both are pending."""
    from redis.exceptions import RedisError
    from services.celery_app import app as celery_app

    try:
        meta = celery_app.backend.get_task_meta(str(task_id))
    except RedisError as error:
        raise HTTPException(503, 'The task queue is not available. Try again in a few minutes.') from error
    # A task waiting for its next attempt has already started.
    status = {'PENDING': 'pending', 'STARTED': 'started', 'RETRY': 'started', 'SUCCESS': 'success', 'FAILURE': 'failure'}
    result = None
    if meta['status'] == 'SUCCESS':
        result = meta['result']
    elif meta['status'] == 'FAILURE':
        # The details, which can include internal addresses, stay in the logs and in the dead letters.
        result = {'error': 'The task failed after all its attempts.'}
    return TaskStatusResponse(task_id=str(task_id), status=status[meta['status']], result=result)
