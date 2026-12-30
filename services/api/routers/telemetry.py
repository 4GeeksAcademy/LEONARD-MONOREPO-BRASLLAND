import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError
from sqlmodel import Session

from services.api.app.database import get_db
from services.telemetry.storage import ALLOWED_PROPERTIES, is_storable, store_events, to_row


logger = logging.getLogger(__name__)
router = APIRouter()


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


@router.post("/events")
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
