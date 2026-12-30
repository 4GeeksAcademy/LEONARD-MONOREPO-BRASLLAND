"""Add one sample ISO week of Brasaland telemetry to check the pipeline.

It only inserts, with fixed ids: running it again changes nothing and existing events are kept.
"""

import json
import os
from datetime import date, datetime, time, timedelta, timezone
from uuid import NAMESPACE_URL, uuid5

from sqlmodel import create_engine, text


WEEK_START = date(2026, 7, 13)


def open_engine():
    database_url = os.environ.get('SUPABASE_DATABASE_URL')
    if not database_url:
        raise RuntimeError('SUPABASE_DATABASE_URL is required')
    if database_url.startswith('postgresql://'):
        database_url = database_url.replace('postgresql://', 'postgresql+psycopg://', 1)
    elif database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql+psycopg://', 1)
    return create_engine(database_url, pool_pre_ping=True)


def seed():
    start = datetime.combine(WEEK_START, time.min, tzinfo=timezone.utc)

    events = [
        ('inbound_order_created', 'COL-01', 'CO', 'COP', 8420000),
        ('stock_waste_registered', 'COL-01', 'CO', 'COP', 610000),
        ('stock_threshold_triggered', 'COL-01', 'CO', 'COP', None),
        ('ingredient_price_variance_detected', 'COL-01', 'CO', 'COP', None),
        ('inbound_order_created', 'COL-02', 'CO', 'COP', 5120000),
        ('stock_waste_registered', 'COL-02', 'CO', 'COP', 300000),
        ('stock_threshold_triggered', 'COL-02', 'CO', 'COP', None),
        ('inbound_order_created', 'COL-03', 'CO', 'COP', 2750000),
        ('stock_waste_registered', 'COL-03', 'CO', 'COP', 275000),
        ('ingredient_price_variance_detected', 'COL-03', 'CO', 'COP', None),
        ('stock_waste_registered', 'COL-04', 'CO', 'COP', 125000),
        ('inbound_order_created', 'FLA-01', 'US', 'USD', 985000),
        ('stock_waste_registered', 'FLA-01', 'US', 'USD', 45000),
        ('stock_threshold_triggered', 'FLA-01', 'US', 'USD', None),
        ('ingredient_price_variance_detected', 'FLA-01', 'US', 'USD', None),
    ]

    engine = open_engine()
    with engine.begin() as connection:
        for index, (event_type, location_id, country, currency, amount) in enumerate(events):
            timestamp = start + timedelta(hours=1 + index)
            properties = {
                'locationId': location_id,
                'country': country,
                'currency': currency,
                'productCategory': 'protein',
            }
            if event_type == 'inbound_order_created':
                properties.update({'totalCost': amount, 'supplierId': f'supplier-{index}', 'orderId': f'order-{index}', 'productCount': 1, 'totalQuantity': 10})
            elif event_type == 'stock_waste_registered':
                properties.update({'cost': amount, 'quantity': 2, 'reason': 'expired'})
            elif event_type == 'stock_threshold_triggered':
                properties.update({'productId': f'ingredient-{location_id}', 'currentStock': 2, 'minimumThreshold': 10, 'daysUntilStockout': 1.5})
            else:
                properties.update({'productId': f'ingredient-{location_id}', 'expectedPrice': 100, 'actualPrice': 125, 'variance': 25})

            connection.execute(text("""
                insert into public.telemetry_events (id, timestamp, service, event_type, tags)
                values (:id, :timestamp, 'backoffice', :event_type, cast(:tags as jsonb))
                on conflict (id) do nothing
            """), {
                'id': uuid5(NAMESPACE_URL, f'brasaland-weekly-seed-{WEEK_START}-{index}'),
                'timestamp': timestamp,
                'event_type': event_type,
                'tags': json.dumps(properties),
            })


if __name__ == '__main__':
    seed()
