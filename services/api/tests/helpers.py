"""Shared helper of the API tests."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from services.api.app.main import app

CREDENTIALS = {"email": "tester@example.com", "password": "Correct-password-123"}


def signed_in_client(test, database=None):
    """Start the API with temporary databases and return a client with a session. It closes with the test."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    environment = patch.dict(os.environ, {
        "AUTH_DB_PATH": str(Path(directory.name) / "auth.json"),
        "SUPPLIERS_DB_PATH": str(database or Path(directory.name) / "suppliers.json"),
        "JWT_SECRET_KEY": "unit-test-secret-not-for-production-123456",
    })
    environment.start()
    test.addCleanup(environment.stop)
    # The tests never use the real inventory database.
    engine = patch("services.api.app.main.engine", None)
    engine.start()
    test.addCleanup(engine.stop)
    client = TestClient(app)
    client.__enter__()
    test.addCleanup(client.__exit__, None, None, None)
    sign_in(client)
    return client


def sign_in(client, email=CREDENTIALS["email"]):
    credentials = {**CREDENTIALS, "email": email}
    client.post("/users", json=credentials)
    token = client.post("/auth/login", json=credentials).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
