from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from scripts.seed_inventory import INGREDIENTS, seed_inventory
from services.api.app.database import get_db
from services.api.app.main import app
from services.api.app.models import Ingredient, IngredientEntry, IngredientExit

BRISKET = {
    "name": "Beef brisket", "sku": "TEST-BEEF-001", "unit": "kg", "category": "meat", "country": "CO",
}


@pytest.fixture
def engine():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def client(monkeypatch, tmp_path, engine):
    monkeypatch.setenv("JWT_SECRET_KEY", "unit-test-secret-not-for-production-123456")
    monkeypatch.setenv("AUTH_DB_PATH", str(tmp_path / "auth.json"))
    monkeypatch.setenv("SUPPLIERS_DB_PATH", str(tmp_path / "suppliers.json"))
    monkeypatch.setattr("services.api.app.main.engine", None)

    def session():
        with Session(engine) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, session)
    with TestClient(app) as client:
        credentials = {"email": "supervisor@example.com", "password": "Correct-password-123"}
        client.user_id = client.post("/users", json=credentials).json()["id"]
        token = client.post("/auth/login", json=credentials).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        yield client


@pytest.fixture
def ingredient(client):
    response = client.post("/inventory/products", json=BRISKET)
    assert response.status_code == 201, response.text
    return response.json()


def receive(client, ingredient, quantity, location_id=1, **extra):
    return client.post("/inventory/orders/inbound", json={
        "ingredient_id": ingredient["id"], "quantity": quantity, "supplier_name": "Carnes del Valle S.A.",
        "location_id": location_id, **extra,
    })


def use(client, ingredient, quantity, location_id=1, reason="consumption", **extra):
    return client.post("/inventory/orders/outbound", json={
        "ingredient_id": ingredient["id"], "quantity": quantity, "reason": reason, "location_id": location_id, **extra,
    })


def stock(client, ingredient, **parameters):
    return client.get(f"/inventory/products/{ingredient['id']}", params=parameters).json()["current_stock"]


def test_new_ingredient_has_the_briefing_fields_and_no_stock(ingredient):
    assert ingredient.items() >= BRISKET.items()
    assert ingredient["current_stock"] == 0


@pytest.mark.parametrize("changes", [
    {"country": "USA"}, {"country": None}, {"category": "carne"}, {"unit": "pound"}, {"current_stock": 5},
])
def test_ingredient_rejects_values_outside_the_briefing(client, changes):
    assert client.post("/inventory/products", json=BRISKET | changes).status_code == 422


def test_sku_is_unique_and_unknown_ingredient_is_404(client, ingredient):
    assert client.post("/inventory/products", json=BRISKET).status_code == 409
    assert client.get("/inventory/products/999").status_code == 404
    assert receive(client, {"id": 999}, 1).status_code == 404
    assert use(client, {"id": 999}, 1).status_code == 404


def test_stock_is_entries_minus_exits(client, ingredient):
    entry = receive(client, ingredient, "10.5")
    assert entry.status_code == 201, entry.text
    assert entry.json()["supplier_name"] == "Carnes del Valle S.A."
    assert entry.json()["user_uuid"] == client.user_id
    receive(client, ingredient, 3, location_id=11)
    exit_ = use(client, ingredient, 4, reason="waste")
    assert exit_.status_code == 201, exit_.text
    assert (exit_.json()["reason"], exit_.json()["user_uuid"]) == ("waste", client.user_id)

    assert client.get("/inventory/products").json()[0]["current_stock"] == 9.5
    assert stock(client, ingredient) == 9.5
    assert stock(client, ingredient, location_id=1) == 6.5
    assert stock(client, ingredient, location_id=11) == 3
    assert client.get("/inventory/products", params={"country": "US"}).json() == []


def test_exit_above_stock_is_rejected_before_writing(client, engine, ingredient):
    receive(client, ingredient, 5)
    response = use(client, ingredient, "5.001")
    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Insufficient stock for ingredient 'Beef brisket'. Available: 5, requested: 5.001."
    )
    with Session(engine) as session:
        assert session.exec(select(IngredientExit)).all() == []
    assert use(client, ingredient, 5).status_code == 201
    assert stock(client, ingredient) == 0


@pytest.mark.parametrize("changes", [
    {"reason": "theft"}, {"location_id": 0}, {"location_id": 15}, {"quantity": 0}, {"quantity": -1},
    {"waste_reason": "expired"},
])
def test_exit_rejects_invalid_values(client, ingredient, changes):
    payload = {"ingredient_id": ingredient["id"], "quantity": 1, "reason": "consumption", "location_id": 1}
    assert client.post("/inventory/orders/outbound", json=payload | changes).status_code == 422


def test_entry_requires_a_supplier_name(client, ingredient):
    assert receive(client, ingredient, 1, supplier_name="  ").status_code == 422


def test_history_includes_ingredient_and_author(client, ingredient):
    receive(client, ingredient, 5, unit_price="4.25", supplier_id="7")
    use(client, ingredient, 1, reason="waste", waste_reason="expired", unit_price="4.25")
    outbound, inbound = client.get("/inventory/orders").json()
    assert (inbound["order_type"], inbound["supplier_name"], inbound["reason"]) == ("inbound", "Carnes del Valle S.A.", None)
    assert (outbound["order_type"], outbound["reason"], outbound["waste_reason"]) == ("outbound", "waste", "expired")
    for order in (inbound, outbound):
        assert (order["ingredient_name"], order["country"], order["user_uuid"]) == ("Beef brisket", "CO", client.user_id)
    assert client.get("/inventory/orders", params={"location_id": 2}).json() == []


def test_second_delivery_reports_the_previous_price(client, ingredient):
    assert receive(client, ingredient, 1, unit_price="4.25").json()["expected_unit_price"] is None
    assert receive(client, ingredient, 1, location_id=2, unit_price="5").json()["expected_unit_price"] == 4.25
    other_supplier = receive(client, ingredient, 1, unit_price="9", supplier_name="MiamiMeat Co.")
    assert other_supplier.json()["expected_unit_price"] is None
    other_currency = receive(client, ingredient, 1, unit_price="9", location_id=11)
    assert other_currency.json()["expected_unit_price"] is None


def test_stock_cannot_be_edited_directly(client, ingredient):
    response = client.patch(
        f"/inventory/products/{ingredient['id']}/direct-edit", json={"location_id": 1, "attempted_quantity_change": 5},
    )
    assert response.status_code == 403
    assert stock(client, ingredient) == 0


def test_every_route_requires_a_session(client):
    del client.headers["Authorization"]
    for path in ("/inventory/products", "/inventory/products/1", "/inventory/orders"):
        assert client.get(path).status_code == 401
    for path in ("/inventory/products", "/inventory/orders/inbound", "/inventory/orders/outbound"):
        assert client.post(path, json={}).status_code == 401


def test_database_enforces_ingredient_and_location(engine):
    for ingredient_id, location_id in ((999, 1), (1, 15)):
        with Session(engine) as session:
            session.add(Ingredient(**BRISKET | {"sku": str(uuid4())}))
            session.commit()
            session.add(IngredientEntry(
                ingredient_id=ingredient_id, quantity=1, supplier_name="Example", location_id=location_id, user_uuid="x",
            ))
            with pytest.raises(IntegrityError):
                session.commit()


def test_seed_matches_the_briefing_and_is_idempotent(client, engine):
    with Session(engine) as session:
        assert seed_inventory(session, client.user_id) == len(INGREDIENTS)
        assert seed_inventory(session, client.user_id) == 0
    stocks = {item["sku"]: item["current_stock"] for item in client.get("/inventory/products").json()}
    assert stocks == {
        "BRS-BEEF-001": 60, "BRS-PORK-001": 28, "BRS-SAUCE-001": 20, "BRS-SAUCE-002": 0, "BRS-PROD-001": 0, "BRS-PKG-001": 0,
    }
    orders = client.get("/inventory/orders").json()
    assert sum(order["order_type"] == "inbound" for order in orders) == 4
    assert [order["reason"] for order in orders if order["order_type"] == "outbound"].count("waste") == 1
    assert all(order["user_uuid"] == client.user_id for order in orders)


def test_product_lists_are_cached_by_filter_until_something_changes(client, engine, ingredient):
    def stock(**params):
        return [item["current_stock"] for item in client.get("/inventory/products", params=params).json()]

    receive(client, ingredient, 10, location_id=1)
    assert stock() == stock(location_id=1) == [10]
    assert stock(location_id=2) == [0] and stock(country="US") == []

    with Session(engine) as session:  # Written behind the API, so the cached list does not know.
        session.add(IngredientEntry(ingredient_id=ingredient["id"], location_id=1, quantity=5, supplier_name="X", user_uuid="x"))
        session.commit()
    assert stock() == [10]

    receive(client, ingredient, 1, location_id=1)
    assert stock() == stock(location_id=1) == [16]


def test_incident_summary_is_refreshed_by_every_write(client):
    before = client.get("/api/incidents/summary").json()
    incident = client.post("/api/incidents", json={
        "title": "Grill does not start", "description": "The second grill does not start since this morning.",
        "category": next(iter(before["by_category"])), "origin": next(iter(before["by_origin"])),
        "branch": next(iter(before["by_branch"])), "status": "open",
    })
    assert incident.status_code == 201, incident.text
    created = client.get("/api/incidents/summary").json()
    assert created["total"] == before["total"] + 1
    client.patch(f"/api/incidents/{incident.json()['id']}/status", json={"status": "discarded"})
    after = client.get("/api/incidents/summary").json()
    assert after["by_status"]["discarded"] == before["by_status"]["discarded"] + 1
