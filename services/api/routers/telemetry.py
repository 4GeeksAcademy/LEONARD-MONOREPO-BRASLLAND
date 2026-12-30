import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError
from sqlmodel import Session

from services.api.app.database import get_db
from services.api.cache import TTLCache
from services.telemetry.analysis import METRICS
from services.telemetry.storage import ALLOWED_PROPERTIES, is_storable, store_events, to_row


logger = logging.getLogger(__name__)
router = APIRouter()
# Separate because it needs a session: browsers send events without one when a page closes.
report_router = APIRouter(prefix="/telemetry", tags=["Telemetry"])

REPORT_DAYS = timedelta(days=7)
report_cache = TTLCache(ttl=60, max_entries=64)


class TelemetryEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    eventId: UUID
    timestamp: AwareDatetime
    sessionId: str = Field(min_length=1, max_length=128)
    userId: str = Field(min_length=1, max_length=128)
    event_type: str = Field(pattern=r"^[a-z]+_[a-z]+(?:_[a-z]+)*$")
    schemaVersion: str = Field(min_length=1, max_length=32)
    requestId: str = Field(min_length=1, max_length=128)
    properties: dict[str, Any]


class TelemetryBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Raw on purpose: each event is validated on its own, so a bad one does not cancel the batch.
    events: list[Any] = Field(max_length=100)


class TelemetryReceipt(BaseModel):
    received: int
    stored: int
    rejected: int


@router.post("/events", response_model=TelemetryReceipt)
def receive_events(batch: TelemetryBatch, session: Annotated[Session, Depends(get_db)]):
    rows = []
    for raw_event in batch.events:
        try:
            event = TelemetryEvent.model_validate(raw_event)
        except ValidationError as error:
            # Only the field names are logged: the values could be sensitive.
            fields = sorted({".".join(map(str, issue["loc"])) or "event" for issue in error.errors()})
            logger.warning("Rejected telemetry event: invalid %s", ", ".join(fields))
            continue
        if event.event_type not in ALLOWED_PROPERTIES:
            logger.warning("Rejected telemetry event: %s is not in the plan", event.event_type)
            continue
        row = to_row(event)
        if not is_storable(row):
            logger.warning("Rejected telemetry event: %s has values that cannot be stored", event.event_type)
            continue
        rows.append(row)
    store_events(session, rows)
    received, stored = len(batch.events), len(rows)
    logger.info("Telemetry batch received=%d stored=%d rejected=%d", received, stored, received - stored)
    return {"received": received, "stored": stored, "rejected": received - stored}


def as_utc(value: datetime) -> datetime:
    """A date without an offset is read as UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class ReportPeriod(BaseModel):
    start: str = Field(serialization_alias="from", validation_alias="from")
    end: str = Field(serialization_alias="to", validation_alias="to")


class DailyEvents(BaseModel):
    date: str
    event_type: str
    count: int


class DailyErrorRate(BaseModel):
    date: str
    event_type: str
    errors: int
    total: int
    error_rate: float


class DailyLatency(BaseModel):
    date: str
    endpoint: str
    requests: int
    average_ms: float


class ReportMetrics(BaseModel):
    events_per_day: list[DailyEvents]
    error_rate_by_type: list[DailyErrorRate]
    api_latency_by_endpoint: list[DailyLatency]


class TelemetryReport(BaseModel):
    period: ReportPeriod
    metrics: ReportMetrics


def build_report(session: Session, start: datetime, end: datetime) -> dict[str, Any]:
    return {
        "period": {"from": start.isoformat(), "to": end.isoformat()},
        "metrics": {name: metric(session, start, end) for name, metric in METRICS.items()},
    }


@report_router.get("/report", response_model=TelemetryReport)
def telemetry_report(
    session: Annotated[Session, Depends(get_db)],
    start_date: datetime | None = None,
    end_date: datetime | None = None,
):
    # The key is what was asked for: "now" changes on each request, so the default period would never be reused.
    key = f"{start_date and as_utc(start_date)}|{end_date and as_utc(end_date)}"
    end = as_utc(end_date) if end_date else datetime.now(timezone.utc)
    start = as_utc(start_date) if start_date else end - REPORT_DAYS
    if start >= end:
        raise HTTPException(400, "start_date must be earlier than end_date.")
    return report_cache.get_or_set(key, lambda: build_report(session, start, end))
