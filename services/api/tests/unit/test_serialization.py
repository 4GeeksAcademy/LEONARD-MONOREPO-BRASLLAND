import json

import pytest
from fastapi.testclient import TestClient

from services.api.app.main import app, telemetry_app

SCHEMAS = {"api": app.openapi(), "telemetry": telemetry_app.openapi()}
# Endpoints that answer with a file instead of JSON.
NOT_JSON = {"/api/incidents/results/export"}
CREDENTIALS = {"email": "owner@example.com", "password": "Correct-password-123"}

OPERATIONS = [
    pytest.param(path, operation, id=f"{method.upper()} {path}")
    for schema in SCHEMAS.values()
    for path, methods in schema["paths"].items()
    for method, operation in methods.items()
    if path not in NOT_JSON
]


@pytest.mark.parametrize(("path", "operation"), OPERATIONS)
def test_every_endpoint_declares_its_response(path, operation):
    for status, response in operation["responses"].items():
        if status.startswith("2") and status != "204":
            schema = response["content"]["application/json"]["schema"]
            assert "$ref" in schema or "$ref" in schema.get("items", {}), f"{path} has no response_model"


def test_no_response_has_a_password_field():
    for document in SCHEMAS.values():
        schemas = document["components"]["schemas"]
        pending = [
            json.dumps(response) for methods in document["paths"].values() for operation in methods.values()
            for response in operation["responses"].values()
        ]
        seen = set()
        while pending:
            text = pending.pop()
            for name in schemas.keys() - seen:
                if f'"#/components/schemas/{name}"' in text:
                    seen.add(name)
                    assert not [field for field in schemas[name].get("properties", {}) if "password" in field], name
                    pending.append(json.dumps(schemas[name]))


def test_auth_answers_have_only_what_the_client_needs(monkeypatch, tmp_path):
    monkeypatch.setenv("JWT_SECRET_KEY", "unit-test-secret-not-for-production-123456")
    monkeypatch.setenv("AUTH_DB_PATH", str(tmp_path / "auth.json"))
    monkeypatch.setenv("SUPPLIERS_DB_PATH", str(tmp_path / "suppliers.json"))
    monkeypatch.setattr("services.api.app.main.engine", None)
    with TestClient(app) as client:
        assert client.post("/users", json=CREDENTIALS).json().keys() == {"id", "created_at"}
        token = client.post("/auth/login", json=CREDENTIALS).json()
        assert token.keys() == {"access_token", "token_type"}
        assert client.post("/auth/forgot-password", json={"email": CREDENTIALS["email"]}).json().keys() == {"message"}
        client.headers["Authorization"] = f"Bearer {token['access_token']}"
        me = client.get("/auth/me").json()
        assert me["email"] == CREDENTIALS["email"]
        assert me.keys() == {"id", "email", "is_active", "role", "created_at", "profile"}
        assert me["profile"].keys() == {"name", "phone", "address"}
