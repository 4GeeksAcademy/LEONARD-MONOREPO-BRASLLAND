from datetime import date

from fastapi import APIRouter, Query, Response, status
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
            select run_id, started_at, ended_at, records_processed, status, captured_errors
            from reporting.pipeline_runs
            order by started_at desc
            limit 1
        """)).mappings().first()
    if row is None:
        return {
            'run_id': '', 'started_at': '1970-01-01T00:00:00Z',
            'ended_at': None, 'records_processed': 0,
            'status': 'FAILED', 'captured_errors': 'No pipeline run has been recorded.',
        }
    return dict(row)


@router.post('/pipeline-runs', response_model=TaskAcceptedResponse, status_code=202)
def trigger_pipeline_run(
    payload: PipelineRunTaskRequest,
    response: Response,
) -> TaskAcceptedResponse:
    from services.celery_app import run_weekly_business_performance
    task = run_weekly_business_performance.apply_async(
        args=[payload.week_start.isoformat()],
    )
    return TaskAcceptedResponse(task_id=task.id)


@tasks_router.get('/tasks/{task_id}', response_model=TaskStatusResponse)
def get_task_status(task_id: str) -> TaskStatusResponse:
    from celery.result import AsyncResult
    from services.celery_app import app as celery_app
    task_result = AsyncResult(task_id, app=celery_app)
    lifecycle = {
        'PENDING': 'pending',
        'RECEIVED': 'pending',
        'STARTED': 'started',
        'RETRY': 'started',
        'SUCCESS': 'success',
        'FAILURE': 'failure',
    }
    result = task_result.result if task_result.ready() else None
    if task_result.failed():
        result = {'error': str(task_result.result)}
    return TaskStatusResponse(
        task_id=task_id,
        status=lifecycle.get(task_result.state, task_result.state.lower()),
        result=result if isinstance(result, dict) else ({'value': result} if result is not None else None),
    )
