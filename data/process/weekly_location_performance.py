from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Iterable, Mapping, Any


SourceRow = Mapping[str, Any]


def iso_week_start(value: date | datetime) -> date:
    if isinstance(value, datetime):
        value = value.date()
    return value - timedelta(days=value.weekday())


def target_week_bounds(target_week_start: date) -> tuple[datetime, datetime]:
    start = datetime.combine(target_week_start, datetime.min.time(), tzinfo=timezone.utc)
    return start, start + timedelta(days=7)


def _valid_row(row: SourceRow) -> tuple[dict[str, Any], str, str, str] | None:
    properties = row.get('properties')
    if not isinstance(properties, Mapping):
        return None
    location_id = properties.get('locationId')
    country = properties.get('country')
    currency = properties.get('currency')
    if not isinstance(location_id, str) or not location_id:
        return None
    if not isinstance(country, str) or not country:
        return None
    if not isinstance(currency, str) or not currency:
        return None
    return dict(properties), location_id, country, currency


def _decimal(value: Any) -> Decimal:
    if value is None:
        return Decimal('0')
    if isinstance(value, bool):
        return Decimal('0')
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal('0')


def purchase_cost_per_location(rows: Iterable[SourceRow]) -> dict[tuple[str, str, str], Decimal]:
    totals: dict[tuple[str, str, str], Decimal] = {}
    for row in rows:
        valid = _valid_row(row)
        if not valid or row.get('event_type') != 'inbound_order_created':
            continue
        properties, location_id, country, currency = valid
        totals[(location_id, country, currency)] = totals.get((location_id, country, currency), Decimal('0')) + _decimal(properties.get('totalCost'))
    return totals


def waste_cost_per_location(rows: Iterable[SourceRow]) -> dict[tuple[str, str, str], Decimal]:
    totals: dict[tuple[str, str, str], Decimal] = {}
    for row in rows:
        valid = _valid_row(row)
        if not valid or row.get('event_type') != 'stock_waste_registered':
            continue
        properties, location_id, country, currency = valid
        totals[(location_id, country, currency)] = totals.get((location_id, country, currency), Decimal('0')) + _decimal(properties.get('cost'))
    return totals


def waste_ratio(purchase_costs: Mapping[tuple[str, str, str], Decimal], waste_costs: Mapping[tuple[str, str, str], Decimal]) -> dict[tuple[str, str, str], Decimal]:
    keys = set(purchase_costs) | set(waste_costs)
    return {
        key: (waste_costs.get(key, Decimal('0')) / purchase_costs[key]
              if purchase_costs.get(key, Decimal('0')) > 0
              else Decimal('0'))
        for key in keys
    }


def stockout_frequency(rows: Iterable[SourceRow]) -> dict[tuple[str, str, str], int]:
    counts: dict[tuple[str, str, str], int] = {}
    for row in rows:
        valid = _valid_row(row)
        if not valid or row.get('event_type') != 'stock_threshold_triggered':
            continue
        _, location_id, country, currency = valid
        key = (location_id, country, currency)
        counts[key] = counts.get(key, 0) + 1
    return counts


def price_alert_frequency(rows: Iterable[SourceRow]) -> dict[tuple[str, str, str], int]:
    counts: dict[tuple[str, str, str], int] = {}
    for row in rows:
        valid = _valid_row(row)
        if not valid or row.get('event_type') != 'ingredient_price_variance_detected':
            continue
        _, location_id, country, currency = valid
        key = (location_id, country, currency)
        counts[key] = counts.get(key, 0) + 1
    return counts


def transform_weekly_location_performance(
    rows: Iterable[SourceRow],
    target_week_start: date,
) -> list[dict[str, Any]]:
    materialized = list(rows)
    purchases = purchase_cost_per_location(materialized)
    wastes = waste_cost_per_location(materialized)
    ratios = waste_ratio(purchases, wastes)
    stockouts = stockout_frequency(materialized)
    alerts = price_alert_frequency(materialized)
    keys = set(purchases) | set(wastes) | set(stockouts) | set(alerts)
    output = []
    for location_id, country, currency in keys:
        key = (location_id, country, currency)
        output.append({
            'location_id': location_id,
            'week_start': target_week_start,
            'country': country,
            'currency': currency,
            'total_purchase_cost': purchases.get(key, Decimal('0')),
            'total_waste_cost': wastes.get(key, Decimal('0')),
            'waste_ratio': ratios.get(key, Decimal('0')),
            'stockout_events_count': stockouts.get(key, 0),
            'price_alert_events_count': alerts.get(key, 0),
        })
    return sorted(output, key=lambda row: (row['location_id'], row['week_start'], row['currency']))
