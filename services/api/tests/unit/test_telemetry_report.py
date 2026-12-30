from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from services.api.app.database import get_db
from services.api.app.main import app
from services.api.routers.telemetry import report_cache
from services.telemetry.analysis import METRICS, api_latency_by_endpoint, error_rate_by_type, events_per_day
from services.telemetry.storage import telemetry_events

START = datetime(2026, 7, 1, tzinfo=timezone.utc)
END = START + timedelta(days=2)


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    telemetry_events.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def record(session, event_type, timestamp, level="info", value=None, **tags):
    session.execute(telemetry_events.insert().values(
        id=uuid4(), timestamp=timestamp, service="backoffice", event_type=event_type, level=level, value=value, tags=tags,
    ))
    session.commit()


@pytest.fixture
def events(session):
    noon, next_day = START + timedelta(hours=12), START + timedelta(days=1)
    record(session, "api_request_completed", START, value=10, endpoint="/a")
    record(session, "api_request_completed", noon, value=20, endpoint="/a")
    record(session, "api_request_completed", noon, "error", 90, endpoint="/b")
    record(session, "api_request_completed", next_day, value=5, endpoint="/a")
    record(session, "api_request_completed", next_day, value=5)
    record(session, "page_viewed", noon, pageUrl="/")
    record(session, "page_viewed", END, pageUrl="/")
    record(session, "page_viewed", START - timedelta(seconds=1), pageUrl="/")
    return session


def test_events_per_day_includes_the_start_and_excludes_the_end(events):
    assert events_per_day(events, START, END) == [
        {"date": "2026-07-01", "event_type": "api_request_completed", "count": 3},
        {"date": "2026-07-01", "event_type": "page_viewed", "count": 1},
        {"date": "2026-07-02", "event_type": "api_request_completed", "count": 2},
    ]


def test_error_rate_by_type(events):
    assert error_rate_by_type(events, START, END) == [
        {"date": "2026-07-01", "event_type": "api_request_completed", "errors": 1, "total": 3, "error_rate": 0.3333},
        {"date": "2026-07-02", "event_type": "api_request_completed", "errors": 0, "total": 2, "error_rate": 0.0},
    ]


def test_latency_ignores_events_without_endpoint(events):
    assert api_latency_by_endpoint(events, START, END) == [
        {"date": "2026-07-01", "endpoint": "/a", "requests": 2, "average_ms": 15.0},
        {"date": "2026-07-01", "endpoint": "/b", "requests": 1, "average_ms": 90.0},
        {"date": "2026-07-02", "endpoint": "/a", "requests": 1, "average_ms": 5.0},
    ]


@pytest.mark.parametrize("metric", METRICS.values())
def test_metrics_are_repeatable_and_accept_periods_without_events(events, metric):
    assert metric(events, START, END) == metric(events, START, END)
    assert metric(events, START - timedelta(days=9), START - timedelta(days=8)) == []


@pytest.fixture
def client(monkeypatch, tmp_path, session):
    monkeypatch.setenv("JWT_SECRET_KEY", "unit-test-secret-not-for-production-123456")
    monkeypatch.setenv("AUTH_DB_PATH", str(tmp_path / "auth.json"))
    monkeypatch.setenv("SUPPLIERS_DB_PATH", str(tmp_path / "suppliers.json"))
    monkeypatch.setattr("services.api.app.main.engine", None)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: session)
    report_cache.clear()
    with TestClient(app) as client:
        credentials = {"email": "engineer@example.com", "password": "Correct-password-123"}
        client.post("/users", json=credentials)
        token = client.post("/auth/login", json=credentials).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        yield client
    report_cache.clear()


def test_report_covers_the_requested_period(client, events):
    report = client.get("/telemetry/report", params={"start_date": "2026-07-01T00:00:00Z", "end_date": "2026-07-03"}).json()
    assert report["period"] == {"from": START.isoformat(), "to": END.isoformat()}
    assert set(report["metrics"]) == set(METRICS)
    assert len(report["metrics"]["events_per_day"]) == 3


def test_report_defaults_to_seven_days_and_is_cached_for_a_minute(client, session, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(report_cache, "_clock", lambda: now[0])
    first = client.get("/telemetry/report").json()
    period = {name: datetime.fromisoformat(value) for name, value in first["period"].items()}
    assert period["to"] - period["from"] == timedelta(days=7)

    record(session, "page_viewed", period["to"] - timedelta(hours=1), pageUrl="/")
    now[0] += 59
    assert client.get("/telemetry/report").json() == first
    now[0] += 2
    assert client.get("/telemetry/report").json()["metrics"]["events_per_day"][0]["count"] == 1


def test_report_rejects_invalid_periods_and_anonymous_requests(client):
    assert client.get("/telemetry/report", params={"start_date": "2026-07-03", "end_date": "2026-07-01"}).status_code == 400
    assert client.get("/telemetry/report", params={"start_date": "yesterday"}).status_code == 422
    del client.headers["Authorization"]
    assert client.get("/telemetry/report").status_code == 401
    # Sending events needs no session, so an invalid body is the only complaint.
    assert client.post("/telemetry/events", json={}).status_code == 422
