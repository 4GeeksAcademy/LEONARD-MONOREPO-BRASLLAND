import pytest
from fastapi.testclient import TestClient

from scripts.seed_incidents import ROOT, seed_incidents
from services.api.app.main import app
from shared.incidents import INCIDENT_BRANCHES, INCIDENT_CATEGORIES

INCIDENT = {
    "title": "Fryer stopped", "description": "The main fryer does not heat.", "category": "equipment_failure",
    "status": "open", "origin": "branch", "branch": "medellin_laureles",
}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("JWT_SECRET_KEY", "unit-test-secret-not-for-production-123456")
    monkeypatch.setenv("AUTH_DB_PATH", str(tmp_path / "auth.json"))
    monkeypatch.setenv("SUPPLIERS_DB_PATH", str(tmp_path / "suppliers.json"))
    monkeypatch.setattr("services.api.app.main.engine", None)
    with TestClient(app, raise_server_exceptions=False) as client:
        credentials = {"email": "manager@example.com", "password": "Correct-password-123"}
        assert client.post("/users", json=credentials).status_code == 201
        token = client.post("/auth/login", json=credentials).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        yield client


def create(client, **changes):
    return client.post("/api/incidents", json=INCIDENT | changes)


def test_requires_a_session(client):
    del client.headers["Authorization"]
    assert client.get("/api/incidents").status_code == 401


def test_empty_database_returns_empty_list_and_zero_metrics(client):
    assert client.get("/api/incidents").json() == []
    summary = client.get("/api/incidents/summary").json()
    assert summary["total"] == 0
    assert summary["by_category"] == dict.fromkeys(INCIDENT_CATEGORIES, 0)
    assert summary["by_branch"] == dict.fromkeys(INCIDENT_BRANCHES, 0)


def test_creates_reads_and_filters(client):
    created = create(client)
    assert created.status_code == 201, created.text
    incident = created.json()
    assert incident["created_at"] == incident["updated_at"]
    assert client.get(f"/api/incidents/{incident['id']}").json() == incident
    assert client.get("/api/incidents/999").status_code == 404
    create(client, origin="internal", branch="central", category="pos_system")
    for field in ("status", "origin", "branch", "category"):
        found = client.get("/api/incidents", params={field: INCIDENT[field]}).json()
        assert len(found) == (2 if field == "status" else 1)


@pytest.mark.parametrize("field, value", [
    ("title", "   "), ("title", "x" * 161), ("description", "abc"), ("category", "EQUIPMENT"),
    ("status", "closed"), ("origin", "web"), ("branch", "COL-01"),
])
def test_invalid_field_returns_400_naming_it_in_plain_language(client, field, value):
    response = create(client, **{field: value})
    assert response.status_code == 400
    [problem] = response.json()["detail"]
    assert problem["field"] == field
    assert problem["message"].startswith(("Enter", "Choose"))
    assert client.get("/api/incidents").json() == []


def test_missing_fields_and_invalid_filters_return_400(client):
    response = client.post("/api/incidents", json={})
    assert response.status_code == 400
    assert {problem["field"] for problem in response.json()["detail"]} == set(INCIDENT)
    assert client.get("/api/incidents", params={"branch": "nowhere"}).status_code == 400


def test_lifecycle_allows_only_the_transitions_of_the_briefing(client):
    allowed = {("open", "in_progress"), ("open", "discarded"), ("in_progress", "resolved"), ("in_progress", "discarded")}
    statuses = ("open", "in_progress", "resolved", "discarded")
    for current in statuses:
        for requested in statuses:
            incident = create(client, status=current).json()
            response = client.patch(f"/api/incidents/{incident['id']}/status", json={"status": requested})
            stored = client.get(f"/api/incidents/{incident['id']}").json()
            if (current, requested) in allowed:
                assert response.status_code == 200
                assert stored["status"] == requested
                assert stored["updated_at"] > incident["updated_at"]
            else:
                assert response.status_code == 400
                assert stored == incident


def test_unexpected_error_hides_its_detail(client, monkeypatch):
    monkeypatch.setattr("services.api.routers.incidents.incident_response", lambda record: 1 / 0)
    response = create(client)
    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred."}


def test_seed_matches_the_briefing_and_is_idempotent(client, capsys):
    source = ROOT / "incidents-brasaland.csv"
    assert seed_incidents(source, app.state.suppliers_db) == (96, 0, 4)
    assert "rejected 4" in capsys.readouterr().out
    assert seed_incidents(source, app.state.suppliers_db) == (0, 96, 4)

    summary = client.get("/api/incidents/summary").json()
    assert summary["total"] == 96
    assert summary["by_status"] == {"open": 32, "in_progress": 0, "resolved": 50, "discarded": 14}
    assert {key: count for key, count in summary["by_category"].items() if count} == {
        "customer_complaint": 48, "equipment_failure": 17, "supply_issue": 22, "staff_issue": 9,
    }
    assert summary["by_origin"] == {"customer": 96, "branch": 0, "internal": 0}
    incidents = client.get("/api/incidents").json()
    assert len(incidents) == 96
    assert all(len(incident["title"]) <= 120 and "source_incident_id" not in incident for incident in incidents)
    saved = client.get(f"/api/incidents/{incidents[0]['id']}").json()
    assert saved["created_at"] == saved["updated_at"] == incidents[0]["created_at"]


def test_seed_translates_incidents_saved_with_the_old_codes(client):
    app.state.suppliers_db.table("incidents").insert({
        **INCIDENT, "category": "FOOD_QUALITY", "branch": "FLA-04",
        "created_at": "2026-01-01T00:00:00+00:00", "updated_at": "2026-01-01T00:00:00+00:00",
    })
    seed_incidents(ROOT / "incidents-brasaland.csv", app.state.suppliers_db)
    incident = client.get("/api/incidents/1").json()
    assert (incident["category"], incident["branch"]) == ("customer_complaint", "orlando_international")
