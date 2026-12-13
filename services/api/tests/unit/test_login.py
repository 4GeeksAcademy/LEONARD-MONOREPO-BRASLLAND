from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jose import jwt
from tinydb import Query

from services.api import auth


@pytest.fixture
def client(database):
    app = FastAPI()
    app.state.jwt_secret = "unit-test-secret-not-for-production-123456"
    app.state.token_expiry = 30
    app.include_router(auth.public_router)
    app.dependency_overrides[auth.get_auth_database] = lambda: database
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize("form", [False, True])
def test_login_issues_signed_identity_and_configured_expiry(client, user, form):
    payload = {"username" if form else "email": "OWNER@example.com", "password": "Correct-password-123"}
    response = client.post("/auth/login", **({"data": payload} if form else {"json": payload}))
    assert response.status_code == 200, response.text
    claims = jwt.decode(response.json()["access_token"], client.app.state.jwt_secret, algorithms=["HS256"])
    assert claims["sub"] == claims["user_id"] == user.id
    assert claims["exp"] - claims["iat"] == 30 * 60
    assert claims["exp"] > datetime.now(timezone.utc).timestamp()


def test_form_accepts_email(client, user):
    response = client.post("/auth/login", data={"email": user.email, "password": "Correct-password-123"})
    assert response.status_code == 200


@pytest.mark.parametrize("password", ["wrong-password", "x" * 73, "\u00e9" * 37])
def test_invalid_password_is_rejected(client, user, password):
    response = client.post("/auth/login", json={"email": user.email, "password": password})
    unknown = client.post("/auth/login", json={"email": "absent@example.com", "password": password})
    assert response.status_code == unknown.status_code == 401
    assert response.json() == unknown.json()


def test_inactive_account_is_rejected(client, database, user):
    database.table("users").update({"is_active": False}, Query().id == user.id)
    response = client.post("/auth/login", json={"email": user.email, "password": "Correct-password-123"})
    assert response.status_code == 401


@pytest.mark.parametrize("payload", [[], {}, {"email": 123, "password": "Valid-password"},
    {"email": "owner@example.com"}, {"email": "owner@example.com", "password": ""},
    {"email": "invalid", "password": "Valid-password"},
    {"email": "owner@example.com", "password": "Valid-password", "extra": True}])
def test_missing_or_wrong_type_credentials_are_rejected(client, payload):
    assert client.post("/auth/login", json=payload).status_code == 422


def test_openapi_documents_json_model_and_form(client):
    schema = client.get("/openapi.json").json()
    content = schema["paths"]["/auth/login"]["post"]["requestBody"]["content"]
    assert content["application/json"]["schema"]["$ref"].endswith("/LoginRequest")
    assert "application/x-www-form-urlencoded" in content