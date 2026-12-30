"""Maps telemetry events to rows of telemetry_events and inserts them. Rows are never updated or deleted."""

import json
from pathlib import Path
from typing import Any

from sqlalchemy import JSON, Column, DateTime, MetaData, Numeric, Table, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlmodel import Session

SCHEMAS = Path(__file__).resolve().parents[2] / "docs" / "telemetry" / "event-schemas.json"
ALLOWED_PROPERTIES = {
    event["event_type"]: frozenset(event["property_allowlist"])
    for event in json.loads(SCHEMAS.read_text(encoding="utf-8"))["events"]
}

# Kept out of SQLModel.metadata: the table is created with services/api/sql/telemetry_events.sql,
# which also sets its indexes and permissions.
telemetry_events = Table(
    "telemetry_events",
    MetaData(),
    Column("id", Uuid, primary_key=True),
    Column("timestamp", DateTime(timezone=True), nullable=False),
    Column("service", Text, nullable=False),
    Column("event_type", Text, nullable=False),
    Column("level", Text),
    Column("value", Numeric),
    Column("message", Text),
    Column("tags", JSONB().with_variant(JSON(), "sqlite")),
)

SERVICE = "backoffice"
EVENT_LEVELS = {
    "api_error_response": "error",
    "background_job_failed": "error",
    "database_query_slow": "warn",
    "direct_stock_edit_rejected": "warn",
    "permission_denied": "warn",
    "stock_validation_failed": "warn",
    "user_login_failed": "warn",
}
SEVERITY_LEVELS = {"info": "info", "warning": "warn", "error": "error", "critical": "error"}
VALUE_PROPERTIES = {
    "api_request_completed": "durationMs",
    "database_query_slow": "durationMs",
    "external_api_call": "durationMs",
    "inbound_order_created": "totalCost",
    "ingredient_price_variance_detected": "variance",
    "outbound_order_created": "totalQuantity",
    "stock_threshold_triggered": "currentStock",
    "stock_waste_registered": "cost",
}


def event_level(event_type: str, properties: dict[str, Any]) -> str:
    if event_type == "service_error_occurred":
        return SEVERITY_LEVELS.get(properties.get("severity"), "error")
    status = properties.get("statusCode")
    if event_type == "api_request_completed" and isinstance(status, int):
        return "error" if status >= 500 else "warn" if status >= 400 else "info"
    return EVENT_LEVELS.get(event_type, "info")


def event_value(event_type: str, properties: dict[str, Any]) -> float | None:
    value = properties.get(VALUE_PROPERTIES.get(event_type))
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def to_row(event) -> dict[str, Any]:
    allowed = ALLOWED_PROPERTIES[event.event_type]
    properties = {key: value for key, value in event.properties.items() if key in allowed}
    message = properties.get("errorMessage")
    return {
        "id": event.eventId,
        "timestamp": event.timestamp,
        "service": SERVICE,
        "event_type": event.event_type,
        "level": event_level(event.event_type, properties),
        "value": event_value(event.event_type, properties),
        "message": message if isinstance(message, str) else None,
        "tags": {
            **properties,
            "_envelope": {
                "sessionId": event.sessionId,
                "userId": event.userId,
                "requestId": event.requestId,
                "schemaVersion": event.schemaVersion,
            },
        },
    }


def is_storable(row: dict[str, Any]) -> bool:
    """PostgreSQL rejects NaN, infinity and the NUL character inside JSON, which would fail the whole batch."""
    try:
        return "\\u0000" not in json.dumps(row["tags"], allow_nan=False)
    except ValueError:
        return False


def store_events(session: Session, rows: list[dict[str, Any]]) -> None:
    """Insert every row with one statement. A batch the browser sends again adds nothing."""
    if not rows:
        return
    session.execute(insert(telemetry_events).values(rows).on_conflict_do_nothing(index_elements=["id"]))
    session.commit()
