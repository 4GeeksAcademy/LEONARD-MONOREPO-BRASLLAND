"""
Brasaland weekly business performance pipeline.

Manual CLI run:
    python data/pipelines/pipeline.py

Intended schedule:
    Every Monday at 07:00 UTC.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

from prefect import flow, task
from prefect.tasks import task_input_hash
from sqlmodel import create_engine, text

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.process.weekly_location_performance import (  # noqa: E402
    iso_week_start,
    target_week_bounds,
    transform_weekly_location_performance as transform_rows,
)

SOURCE_EVENT_TYPES = (
    'inbound_order_created',
    'stock_waste_registered',
    'stock_threshold_triggered',
    'ingredient_price_variance_detected',
    'outbound_order_created',
)


def start_pipeline_run() -> str:
    import uuid
    engine = open_database_engine()
    run_id = str(uuid.uuid4())
    sql = "INSERT INTO reporting.pipeline_runs (run_id, started_at, ended_at, records_processed, status, captured_errors) VALUES (:run_id, now(), NULL, 0, 'RUNNING', NULL)"
    with engine.begin() as connection:
        connection.execute(text(sql), {'run_id': run_id})
    return run_id


def finish_pipeline_run(run_id: str, records_processed: int, status: str, captured_errors: str | None) -> None:
    engine = open_database_engine()
    sql = "UPDATE reporting.pipeline_runs SET ended_at = now(), records_processed = :records_processed, status = :status, captured_errors = :captured_errors WHERE run_id = :run_id"
    with engine.begin() as connection:
        connection.execute(text(sql), {
            'run_id': run_id,
            'records_processed': records_processed,
            'status': status,
            'captured_errors': captured_errors,
        })


def open_database_engine():
    database_url = os.environ.get('SUPABASE_DATABASE_URL')
    if not database_url:
        host = os.environ.get('SUPABASE_DB_HOST')
        port = os.environ.get('SUPABASE_DB_PORT')
        database = os.environ.get('SUPABASE_DB_DATABASE') or os.environ.get('SUPABASE_DB_NAME')
        username = os.environ.get('SUPABASE_DB_USER')
        password = os.environ.get('SUPABASE_DB_PASSWORD')
        if not all((host, port, database, username, password)):
            raise RuntimeError(
                'Set SUPABASE_DATABASE_URL or SUPABASE_DB_HOST, SUPABASE_DB_PORT, '
                'SUPABASE_DB_DATABASE, SUPABASE_DB_USER, and SUPABASE_DB_PASSWORD.'
            )
        database_url = f'postgresql+psycopg://{username}:{password}@{host}:{port}/{database}'
    elif database_url.startswith('postgresql://'):
        database_url = database_url.replace('postgresql://', 'postgresql+psycopg://', 1)
    elif database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql+psycopg://', 1)
    return create_engine(database_url, pool_pre_ping=True)


# Extract retries absorb transient DNS, connection and timeout failures.
# Three attempts with a 10-second delay give the database connection or DNS enough time to recover.
@task(name='extract_week', retries=3, retry_delay_seconds=10)
def extract_week(target_week_start: date) -> list[dict[str, Any]]:
    """Read telemetry_events read-only for one ISO week and five BRIEFING events."""
    week_start, week_end = target_week_bounds(target_week_start)
    engine = open_database_engine()
    with engine.connect() as connection:
        rows = connection.execute(text("""
            select event_type, properties
            from reporting.telemetry_events
            where event_type in (
                'inbound_order_created',
                'stock_waste_registered',
                'stock_threshold_triggered',
                'ingredient_price_variance_detected',
                'outbound_order_created'
            )
              and timestamp >= :week_start
              and timestamp < :week_end
            order by timestamp
        """), {'week_start': week_start, 'week_end': week_end}).mappings().all()
    return [dict(row) for row in rows]


def _transform_cache_key(context, parameters):
    # Cache key: target ISO week + source row count/checksum + pipeline schema version.
    # A 24-hour window is appropriate for a weekly run because source semantics stay stable for the week.
    rows = parameters.get('rows', [])
    checksum = hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()
    return task_input_hash(context, {
        'target_week_start': str(parameters.get('target_week_start')),
        'source_count': len(rows),
        'source_checksum': checksum,
        'pipeline_schema_version': 'weekly-location-v1',
    })


@task(
    name='transform_weekly_location_performance',
    cache_key_fn=_transform_cache_key,
    cache_expiration=timedelta(hours=24),
)
def transform_weekly_location_performance(
    rows: list[dict[str, Any]],
    target_week_start: date,
) -> list[dict[str, Any]]:
    return transform_rows(rows, target_week_start)


# Load retries absorb transient transaction conflicts, connection drops and pool saturation.
# Three attempts with a 15-second delay leaves time for the pool or transaction to recover.
@task(name='load_weekly_location_performance', retries=3, retry_delay_seconds=15)
def load_weekly_location_performance(rows: list[dict[str, Any]]) -> int:
    """Upsert one row per location_id and week_start conflict key."""
    if not rows:
        return 0
    engine = open_database_engine()
    statement = text("""
        insert into reporting.weekly_location_performance (
            location_id, country, week_start, total_purchase_cost,
            total_waste_cost, waste_ratio, stockout_events_count,
            price_alert_events_count, currency, computed_at
        ) values (
            :location_id, :country, :week_start, :total_purchase_cost,
            :total_waste_cost, :waste_ratio, :stockout_events_count,
            :price_alert_events_count, :currency, now()
        )
        on conflict (location_id, week_start) do update set
            country = excluded.country,
            total_purchase_cost = excluded.total_purchase_cost,
            total_waste_cost = excluded.total_waste_cost,
            waste_ratio = excluded.waste_ratio,
            stockout_events_count = excluded.stockout_events_count,
            price_alert_events_count = excluded.price_alert_events_count,
            currency = excluded.currency,
            computed_at = excluded.computed_at
    """)
    written = 0
    with engine.begin() as connection:
        for row in rows:
            result = connection.execute(statement, {
                'location_id': row['location_id'],
                'country': row['country'],
                'week_start': row['week_start'],
                'total_purchase_cost': row['total_purchase_cost'],
                'total_waste_cost': row['total_waste_cost'],
                'waste_ratio': row['waste_ratio'],
                'stockout_events_count': row['stockout_events_count'],
                'price_alert_events_count': row['price_alert_events_count'],
                'currency': row['currency'],
            })
            written += result.rowcount or 0
    return written


@task(name='write_pipeline_eval_snapshot')
def write_pipeline_eval_snapshot(
    target_week_start: date,
    rows: list[dict[str, Any]],
) -> str:
    """Write a small validation artifact for the processed week."""
    if os.environ.get('FORCE_EVAL_SNAPSHOT_FAILURE') == '1':
        raise RuntimeError('Deliberate optional eval snapshot failure')

    totals = {}
    for row in rows:
        currency = row['currency']
        totals.setdefault(currency, {
            'total_purchase_cost': Decimal('0'),
            'total_waste_cost': Decimal('0'),
        })
        totals[currency]['total_purchase_cost'] += row['total_purchase_cost']
        totals[currency]['total_waste_cost'] += row['total_waste_cost']

    artifact = {
        'week_start': target_week_start.isoformat(),
        'row_count': len(rows),
        'per_currency_totals': {
            currency: {
                'total_purchase_cost': str(values['total_purchase_cost']),
                'total_waste_cost': str(values['total_waste_cost']),
            }
            for currency, values in sorted(totals.items())
        },
    }
    output_dir = ROOT / 'data' / 'eval'
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f'weekly-location-{target_week_start.isoformat()}.json'
    path.write_text(json.dumps(artifact, indent=2) + '\n')
    return str(path)


def _state_failed(state):
    try:
        return state.is_failed()
    except AttributeError:
        return False


def _state_result(state):
    try:
        return state.result(raise_on_failure=False)
    except AttributeError:
        return state.result()


@flow(name='weekly_business_performance')
def weekly_business_performance(target_week_start: date | None = None) -> dict[str, Any]:
    if target_week_start is None:
        today = datetime.now(timezone.utc).date()
        target_week_start = iso_week_start(today - timedelta(days=7))
    else:
        target_week_start = iso_week_start(target_week_start)

    run_id = start_pipeline_run()
    try:
        extracted_state = extract_week.submit(target_week_start, return_state=True)
    except Exception as error:
        captured_errors = f'extract_week: {error}'
        finish_pipeline_run(run_id, 0, 'FAILED', captured_errors)
        return {
            'run_id': run_id,
            'week_start': target_week_start.isoformat(),
            'status': 'FAILED',
            'captured_errors': captured_errors,
            'extracted_records': 0,
            'rows_written': 0,
            'optional_snapshot': 'not_run',
        }
    if _state_failed(extracted_state):
        captured_errors = f'extract_week: {_state_result(extracted_state)}'
        finish_pipeline_run(run_id, 0, 'FAILED', captured_errors)
        return {
            'run_id': run_id,
            'week_start': target_week_start.isoformat(),
            'status': 'FAILED',
            'captured_errors': captured_errors,
            'extracted_records': 0,
            'rows_written': 0,
            'optional_snapshot': 'not_run',
        }

    extracted_rows = _state_result(extracted_state)
    try:
        transformed_state = transform_weekly_location_performance.submit(
            extracted_rows,
            target_week_start,
            return_state=True,
        )
    except Exception as error:
        captured_errors = f'transform_weekly_location_performance: {error}'
        finish_pipeline_run(run_id, len(extracted_rows), 'FAILED', captured_errors)
        return {
            'run_id': run_id,
            'week_start': target_week_start.isoformat(),
            'status': 'FAILED',
            'captured_errors': captured_errors,
            'extracted_records': len(extracted_rows),
            'rows_written': 0,
            'optional_snapshot': 'not_run',
        }
    if _state_failed(transformed_state):
        captured_errors = f'transform_weekly_location_performance: {_state_result(transformed_state)}'
        finish_pipeline_run(run_id, len(extracted_rows), 'FAILED', captured_errors)
        return {
            'run_id': run_id,
            'week_start': target_week_start.isoformat(),
            'status': 'FAILED',
            'captured_errors': captured_errors,
            'extracted_records': len(extracted_rows),
            'rows_written': 0,
            'optional_snapshot': 'not_run',
        }

    transformed_rows = _state_result(transformed_state)
    try:
        load_state = load_weekly_location_performance.submit(
            transformed_rows,
            return_state=True,
        )
    except Exception as error:
        captured_errors = f'load_weekly_location_performance: {error}'
        finish_pipeline_run(run_id, len(extracted_rows), 'FAILED', captured_errors)
        return {
            'run_id': run_id,
            'week_start': target_week_start.isoformat(),
            'status': 'FAILED',
            'captured_errors': captured_errors,
            'extracted_records': len(extracted_rows),
            'rows_written': 0,
            'optional_snapshot': 'not_run',
        }
    if _state_failed(load_state):
        captured_errors = f'load_weekly_location_performance: {_state_result(load_state)}'
        finish_pipeline_run(run_id, len(extracted_rows), 'FAILED', captured_errors)
        return {
            'run_id': run_id,
            'week_start': target_week_start.isoformat(),
            'status': 'FAILED',
            'captured_errors': captured_errors,
            'extracted_records': len(extracted_rows),
            'rows_written': 0,
            'optional_snapshot': 'not_run',
        }
    written = _state_result(load_state)

    optional_state = write_pipeline_eval_snapshot.submit(
        target_week_start,
        transformed_rows,
        return_state=True,
    )
    optional_snapshot = 'completed'
    optional_error = None
    if _state_failed(optional_state):
        optional_snapshot = 'failed_non_critical'
        optional_error = str(_state_result(optional_state))

    finish_pipeline_run(run_id, len(extracted_rows), 'COMPLETED', optional_error)
    return {
        'run_id': run_id,
        'week_start': target_week_start.isoformat(),
        'status': 'COMPLETED',
        'captured_errors': optional_error,
        'extracted_records': len(extracted_rows),
        'rows_written': written,
        'optional_snapshot': optional_snapshot,
    }


if __name__ == '__main__':
    result = weekly_business_performance()
    print(result)
