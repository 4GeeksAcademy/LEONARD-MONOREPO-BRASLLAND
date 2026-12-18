from decimal import Decimal

from data.process.weekly_location_performance import (
    purchase_cost_per_location,
    waste_cost_per_location,
    waste_ratio,
    stockout_frequency,
    price_alert_frequency,
    transform_weekly_location_performance,
)


def event(event_type, location_id='COL-01', country='CO', currency='COP', **properties):
    return {
        'event_type': event_type,
        'properties': {
            'locationId': location_id,
            'country': country,
            'currency': currency,
            **properties,
        },
    }


def test_purchase_cost_per_location_uses_brasaland_total_cost():
    rows = [
        event('inbound_order_created', totalCost='1000000'),
        event('inbound_order_created', totalCost=250000),
    ]
    result = purchase_cost_per_location(rows)
    assert result[('COL-01', 'CO', 'COP')] == Decimal('1250000')


def test_waste_cost_per_location_uses_brasaland_cost():
    rows = [
        event('stock_waste_registered', cost='72000'),
        event('stock_waste_registered', cost=18000),
    ]
    result = waste_cost_per_location(rows)
    assert result[('COL-01', 'CO', 'COP')] == Decimal('90000')


def test_stockout_frequency_counts_trigger_events():
    rows = [
        event('stock_threshold_triggered'),
        event('stock_threshold_triggered'),
        event('stock_waste_registered', cost=100),
    ]
    assert stockout_frequency(rows)[('COL-01', 'CO', 'COP')] == 2


def test_price_alert_frequency_counts_variance_events():
    rows = [
        event('ingredient_price_variance_detected'),
        event('ingredient_price_variance_detected'),
    ]
    assert price_alert_frequency(rows)[('COL-01', 'CO', 'COP')] == 2


def test_waste_ratio_is_hand_calculable_from_briefing_definition():
    purchases = {('COL-01', 'CO', 'COP'): Decimal('1000000')}
    waste = {('COL-01', 'CO', 'COP'): Decimal('72000')}
    assert waste_ratio(purchases, waste)[('COL-01', 'CO', 'COP')] == Decimal('0.072')


def test_waste_ratio_is_zero_when_there_were_no_purchases():
    purchases = {('COL-04', 'CO', 'COP'): Decimal('0')}
    waste = {('COL-04', 'CO', 'COP'): Decimal('125000')}
    assert waste_ratio(purchases, waste)[('COL-04', 'CO', 'COP')] == Decimal('0')


def test_malformed_location_is_skipped_and_string_cost_is_counted():
    rows = [
        event('stock_waste_registered', location_id=None, cost='125000'),
        event('inbound_order_created', location_id='COL-02', totalCost='500000'),
    ]
    assert waste_cost_per_location(rows) == {}
    assert purchase_cost_per_location(rows)[('COL-02', 'CO', 'COP')] == Decimal('500000')


def test_missing_currency_is_skipped():
    rows = [{
        'event_type': 'inbound_order_created',
        'properties': {'locationId': 'COL-01', 'country': 'CO', 'totalCost': 100},
    }]
    assert purchase_cost_per_location(rows) == {}


def test_cop_and_usd_locations_are_never_summed_together():
    rows = [
        event('inbound_order_created', location_id='COL-01', country='CO', currency='COP', totalCost=100),
        event('inbound_order_created', location_id='FLA-01', country='US', currency='USD', totalCost=200),
    ]
    result = purchase_cost_per_location(rows)
    assert result == {
        ('COL-01', 'CO', 'COP'): Decimal('100'),
        ('FLA-01', 'US', 'USD'): Decimal('200'),
    }
