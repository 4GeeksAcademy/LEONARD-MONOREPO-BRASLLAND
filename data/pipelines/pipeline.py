"""
Brasaland weekly business performance pipeline.

Manual CLI run:
    python data/pipelines/pipeline.py

Intended schedule:
    Every Monday at 07:00 UTC.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import os
from pathlib import Path
import sys
from typing import Any, Iterable

from prefect import flow, task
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
        database_url = (
            f'postgresql+psycopg://{username}:{password}@{host}:{port}/{database}'
        )
    elif database_url.startswith('postgresql://'):
        database_url = database_url.replace('postgresql://', 'postgresql+psycopg://', 1)
    elif database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql+psycopg://', 1)
    return create_engine(database_url, pool_pre_ping=True)


@task(name='extract_week')
def extract_week(target_week_start: date) -> list[dict[str, Any]]:
    """Read telemetry_events read-only for one ISO week and five BRIEFING events."""
    week_start, week_end = target_week_bounds(target_week_start)
    engine = open_database_engine()
    with engine.connect() as connection:
        rows = connection.execute(text("""
            select event_type, properties
            from telemetry_events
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


@task(name='transform_weekly_location_performance')
def transform_weekly_location_performance(
    rows: list[dict[str, Any]],
    target_week_start: date,
) -> list[dict[str, Any]]:
    return transform_rows(rows, target_week_start)


@task(name='load_weekly_location_performance')
def load_weekly_location_performance(rows: list[dict[str, Any]]) -> int:
    """Upsert one row per location_id and week_start conflict key."""
    if not rows:
        return 0
    engine = open_database_engine()
    statement = text("""
        insert into reporting.weekly_location_performance (
            location_id,
            country,
            week_start,
            total_purchase_cost,
            total_waste_cost,
            waste_ratio,
            stockout_events_count,
            price_alert_events_count,
            currency,
            computed_at
        ) values (
            :location_id,
            :country,
            :week_start,
            :total_purchase_cost,
            :total_waste_cost,
            :waste_ratio,
            :stockout_events_count,
            :price_alert_events_count,
            :currency,
            now()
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


@flow(name='weekly_business_performance')
def weekly_business_performance(target_week_start: date | None = None) -> dict[str, Any]:
    if target_week_start is None:
        today = datetime.now(timezone.utc).date()
        target_week_start = iso_week_start(today - timedelta(days=7))
    else:
        target_week_start = iso_week_start(target_week_start)

    extracted = extract_week(target_week_start)
    transformed = transform_weekly_location_performance(extracted, target_week_start)
    written = load_weekly_location_performance(transformed)
    return {
        'week_start': target_week_start.isoformat(),
        'extracted_records': len(extracted),
        'rows_written': written,
    }


if __name__ == '__main__':
    result = weekly_business_performance()
    print(result)
