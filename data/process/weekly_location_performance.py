from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Iterable, Mapping, Any


SourceRow = Mapping[str, Any]


def iso_week_start(value: date | datetime) -> date:
    if isinstance(value, datetime):
        value = value.date()
    return value - timedelta(days=value.weekday())


def target_week_bounds(target_week_start: date) -> tuple[datetime, datetime]:
    start = datetime.combine(target_week_start, datetime.min.time(), tzinfo=timezone.utc)
    return start, start + timedelta(days=7)


def _decimal(value: Any) -> Decimal:
    if value is None:
        return Decimal('0')
    return Decimal(str(value))


def transform_weekly_location_performance(
    rows: Iterable[SourceRow],
    target_week_start: date,
) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, date, str, str], dict[str, Any]] = {}

    for row in rows:
        properties = row.get('properties')
        if not isinstance(properties, Mapping):
            continue

        location_id = properties.get('locationId')
        country = properties.get('country')
        currency = properties.get('currency')
        event_type = row.get('event_type')
        if not location_id or not country or not currency:
            continue

        key = (str(location_id), target_week_start, str(country), str(currency))
        aggregate = grouped.setdefault(key, {
            'location_id': key[0],
            'week_start': target_week_start,
            'country': key[2],
            'currency': key[3],
            'total_purchase_cost': Decimal('0'),
            'total_waste_cost': Decimal('0'),
            'stockout_events_count': 0,
            'price_alert_events_count': 0,
        })

        if event_type == 'inbound_order_created':
            aggregate['total_purchase_cost'] += _decimal(properties.get('totalCost'))
        elif event_type == 'stock_waste_registered':
            aggregate['total_waste_cost'] += _decimal(properties.get('cost'))
        elif event_type == 'stock_threshold_triggered':
            aggregate['stockout_events_count'] += 1
        elif event_type == 'ingredient_price_variance_detected':
            aggregate['price_alert_events_count'] += 1

    output: list[dict[str, Any]] = []
    for aggregate in grouped.values():
        purchase = aggregate['total_purchase_cost']
        waste = aggregate['total_waste_cost']
        aggregate['waste_ratio'] = waste / purchase if purchase > 0 else Decimal('0')
        output.append(aggregate)
    return sorted(output, key=lambda row: (row['location_id'], row['week_start'], row['currency']))
