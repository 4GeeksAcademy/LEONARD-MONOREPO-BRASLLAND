"""Technical metrics of the platform, calculated from telemetry_events.

Each function loads only its events for the period (start included, end excluded, both in UTC),
refines them in Pandas, groups them and returns records that can be sent as JSON.
"""

from datetime import datetime

import pandas as pd
from sqlalchemy import select
from sqlmodel import Session

from services.telemetry.storage import ALLOWED_PROPERTIES, telemetry_events


def load_events(
    session: Session, event_types: list[str], columns: list[str], start_date: datetime, end_date: datetime,
) -> pd.DataFrame:
    table = telemetry_events.c
    query = (
        select(*(table[column] for column in ["timestamp", *columns]))
        .where(table.event_type.in_(event_types))
        .where(table.timestamp >= start_date)
        .where(table.timestamp < end_date)
    )
    return pd.DataFrame(session.execute(query).all(), columns=["timestamp", *columns])


def add_day(events: pd.DataFrame) -> pd.DataFrame:
    timestamps = pd.to_datetime(events["timestamp"], utc=True)
    return events.assign(date=timestamps.dt.strftime("%Y-%m-%d"))


def events_per_day(session: Session, start_date: datetime, end_date: datetime) -> list[dict]:
    """Which events occur, and how often each day?"""
    events = load_events(session, sorted(ALLOWED_PROPERTIES), ["event_type"], start_date, end_date)
    if events.empty:
        return []
    counts = add_day(events).groupby(["date", "event_type"])["timestamp"].count()
    return counts.reset_index(name="count").to_dict(orient="records")


def error_rate_by_type(session: Session, start_date: datetime, end_date: datetime) -> list[dict]:
    """Which part of each technical signal is an error, day by day?"""
    types = ["api_request_completed", "external_api_call", "service_error_occurred"]
    events = load_events(session, types, ["event_type", "level"], start_date, end_date)
    if events.empty:
        return []
    events = add_day(events).assign(error=events["level"].eq("error"))
    rates = events.groupby(["date", "event_type"])["error"].agg(errors="sum", total="count", error_rate="mean")
    return rates.round({"error_rate": 4}).reset_index().to_dict(orient="records")


def api_latency_by_endpoint(session: Session, start_date: datetime, end_date: datetime) -> list[dict]:
    """How long does each API endpoint take to answer, day by day?"""
    events = load_events(session, ["api_request_completed"], ["value", "tags"], start_date, end_date)
    events = events.assign(endpoint=events["tags"].str.get("endpoint"), value=pd.to_numeric(events["value"]))
    events = events.dropna(subset=["endpoint", "value"])
    if events.empty:
        return []
    latency = add_day(events).groupby(["date", "endpoint"])["value"].agg(requests="count", average_ms="mean")
    return latency.round({"average_ms": 1}).reset_index().to_dict(orient="records")


METRICS = {
    "events_per_day": events_per_day,
    "error_rate_by_type": error_rate_by_type,
    "api_latency_by_endpoint": api_latency_by_endpoint,
}
