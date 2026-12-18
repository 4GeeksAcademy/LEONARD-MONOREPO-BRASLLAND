from datetime import date

from fastapi import APIRouter, Query
from sqlmodel import create_engine, text

from data.pipelines.pipeline import weekly_business_performance
from services.api.app.database import get_db
from services.reporting.models import (
    PipelineRunLatestResponse,
    PipelineRunTriggerResponse,
    WeeklyLocationPerformanceItem,
    WeeklyLocationPerformanceResponse,
)


router = APIRouter(prefix='/reporting', tags=['Reporting'])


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


@router.post('/pipeline-runs', response_model=PipelineRunTriggerResponse)
def trigger_pipeline_run():
    result = weekly_business_performance()
    return result
