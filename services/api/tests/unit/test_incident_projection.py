from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.api.database import get_database
from services.api.routers.incidents import router


def test_list_projection_preserves_description_and_detail_is_full(database):
    incident_id = database.table("incidents").insert({
        "title": "Equipment issue",
        "description": "The grill needs maintenance.",
        "category": "equipment_failure",
        "status": "open",
        "origin": "customer",
        "branch": "medellin_centro",
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-02T00:00:00Z",
    })
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_database] = lambda: database
    with TestClient(app) as client:
        listing = client.get("/api/incidents")
        detail = client.get(f"/api/incidents/{incident_id}")
    assert listing.status_code == 200, listing.text
    assert detail.status_code == 200, detail.text
    assert listing.json()[0]["description"] == "The grill needs maintenance."
    assert "updated_at" not in listing.json()[0]
    assert detail.json()["updated_at"].startswith("2026-01-02")
    assert detail.json()["description"] == listing.json()[0]["description"]
