import json
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from services.api.app.database import get_db
from services.api.app.main import telemetry_app


class RecordingSession:
    """Stands in for the database and keeps what would be written."""

    def __init__(self):
        self.statements = []
        self.commits = 0

    def execute(self, statement):
        self.statements.append(statement.compile(dialect=postgresql.dialect()))

    def commit(self):
        self.commits += 1


@pytest.fixture
def session(monkeypatch):
    session = RecordingSession()
    monkeypatch.setitem(telemetry_app.dependency_overrides, get_db, lambda: session)
    return session


@pytest.fixture
def client(session):
    return TestClient(telemetry_app)


def event(event_type="page_viewed", properties=None, **changes):
    return {
        "eventId": str(uuid4()), "timestamp": datetime.now(timezone.utc).isoformat(), "sessionId": "session-1",
        "userId": "user-1", "event_type": event_type, "schemaVersion": "1.1", "requestId": "request-1",
        "properties": {"pageUrl": "/backoffice/"} if properties is None else properties,
    } | changes


def send(client, *events):
    response = client.post("/events", json={"events": events})
    assert response.status_code == 200, response.text
    return response.json()


def test_invalid_events_do_not_cancel_the_batch(client, session):
    result = send(
        client, event(), event(eventId="not-a-uuid"), event(timestamp="2026-01-01T10:00:00"), event(event_type="unknown_event"),
        event(extra="field"), "text", None, event(),
    )
    assert result == {"received": 8, "stored": 2, "rejected": 6}
    assert len(session.statements) == session.commits == 1
    assert str(session.statements[0]).count("INSERT") == 1
    assert "ON CONFLICT (id) DO NOTHING" in str(session.statements[0])


def test_values_the_database_cannot_store_are_rejected(client):
    body = json.dumps({"events": [
        event(), event(properties={"pageUrl": "a\x00b"}), event(properties={"timeOnPage": float("nan")}),
    ]})
    response = client.post("/events", content=body, headers={"Content-Type": "application/json"})
    assert response.json() == {"received": 3, "stored": 1, "rejected": 2}


def test_nothing_is_written_without_valid_events(client, session):
    assert send(client) == {"received": 0, "stored": 0, "rejected": 0}
    assert send(client, {}) == {"received": 1, "stored": 0, "rejected": 1}
    assert session.statements == []


def test_only_allowed_properties_are_stored(client, session):
    send(client, event(properties={"pageUrl": "/backoffice/", "email": "person@example.com"}))
    values = session.statements[0].params
    assert values["tags_m0"] == {
        "pageUrl": "/backoffice/",
        "_envelope": {
            "sessionId": "session-1", "userId": "user-1", "requestId": "request-1", "schemaVersion": "1.1",
        },
    }
    assert values["service_m0"] == "backoffice"


@pytest.mark.parametrize(("event_type", "properties", "level", "value", "message"), [
    ("page_viewed", {"pageUrl": "/"}, "info", None, None),
    ("api_request_completed", {"statusCode": 200, "durationMs": 12.5}, "info", 12.5, None),
    ("api_request_completed", {"statusCode": 404, "durationMs": 3}, "warn", 3, None),
    ("api_request_completed", {"statusCode": 503, "durationMs": 3}, "error", 3, None),
    ("service_error_occurred", {"severity": "warning", "errorMessage": "Timeout"}, "warn", None, "Timeout"),
    ("service_error_occurred", {"severity": "critical", "errorMessage": "Down"}, "error", None, "Down"),
    ("user_login_failed", {"failureReason": "invalid_password"}, "warn", None, None),
    ("stock_waste_registered", {"cost": 90000}, "info", 90000, None),
])
def test_level_value_and_message(client, session, event_type, properties, level, value, message):
    send(client, event(event_type, properties))
    values = session.statements[0].params
    assert (values["level_m0"], values["value_m0"], values["message_m0"]) == (level, value, message)


def test_a_missing_database_is_reported_so_the_browser_retries(client, monkeypatch):
    def unavailable():
        raise HTTPException(503, "Inventory database is not configured.")

    monkeypatch.setitem(telemetry_app.dependency_overrides, get_db, unavailable)
    assert client.post("/events", json={"events": [event()]}).status_code == 503


def test_batch_must_have_a_list_of_at_most_100_events(client):
    assert client.post("/events", json={"events": "text"}).status_code == 422
    assert client.post("/events", json={"events": [event()] * 101}).status_code == 422
