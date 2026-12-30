from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.reporting import endpoints

MONDAY = date(2026, 7, 13)


class Result:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self

    def all(self):
        return self.rows

    def first(self):
        return self.rows[0] if self.rows else None

    def scalar(self):
        return next(iter(self.rows[0].values())) if self.rows else None


@pytest.fixture
def database(monkeypatch):
    """Answers each query with the next prepared rows."""
    answers = []

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *error):
            return False

        def execute(self, statement, parameters=None):
            return Result(answers.pop(0))

    monkeypatch.setattr(endpoints, "open_reporting_engine", lambda: SimpleNamespace(connect=Connection))
    return answers


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(endpoints.router)
    return TestClient(app)


def test_kpis_follow_the_contract_of_the_briefing(client, database):
    location = {
        "location_id": "COL-01", "country": "CO", "total_purchase_cost": Decimal("8420000"),
        "total_waste_cost": Decimal("610000"), "waste_ratio": Decimal("0.0724"), "stockout_events_count": 1,
        "price_alert_events_count": 1, "currency": "COP",
    }
    database.extend([[{"max": MONDAY}], [location]])
    assert client.get("/reporting/weekly-location-performance").json() == {
        "week_start": "2026-07-13",
        "locations": [location | {"total_purchase_cost": 8420000, "total_waste_cost": 610000, "waste_ratio": 0.0724}],
    }


def test_latest_run_returns_its_metadata_or_404(client, database):
    run = {
        "run_id": "run-1", "started_at": datetime(2026, 7, 20, 7, tzinfo=timezone.utc), "ended_at": None,
        "records_processed": 15, "status": "COMPLETED", "captured_errors": None,
    }
    database.extend([[run], []])
    assert client.get("/reporting/pipeline-runs/latest").json()["records_processed"] == 15
    assert client.get("/reporting/pipeline-runs/latest").status_code == 404
