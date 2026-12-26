import os
import tempfile
from pathlib import Path

# Must be set before the app is imported: settings are read at import time.
_folder = tempfile.mkdtemp(prefix="foolscap-tests-")
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{Path(_folder) / 't.db'}"
os.environ["DEMO_MODE"] = "true"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.main import app
from app.seed import DEMO_PASSWORD, seed_demo_data


@pytest.fixture(autouse=True)
def fresh_database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_demo_data(db)


def sign_in(name: str) -> TestClient:
    client = TestClient(app)
    body = {"email": f"{name}@example.com", "password": DEMO_PASSWORD}
    assert client.post("/api/auth/login", json=body).status_code == 200
    return client


@pytest.fixture
def asha() -> TestClient:
    return sign_in("asha")


@pytest.fixture
def ben() -> TestClient:
    return sign_in("ben")


@pytest.fixture
def chitra() -> TestClient:
    return sign_in("chitra")


@pytest.fixture
def anonymous() -> TestClient:
    return TestClient(app)
