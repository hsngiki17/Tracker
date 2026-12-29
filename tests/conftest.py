"""Shared setup: the tests use a separate database, and every test starts with empty tables."""

import os

import pytest

DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://postgres:localdev@localhost:5432/tracker_test")
assert DATABASE_URL.endswith("_test"), "The tests empty the tables, so never use the real database"

os.environ["DATABASE_URL"] = DATABASE_URL            # Set before importing the app, which reads them
os.environ["DEVICE_IDS"] = "phone-1,phone-2"

from fastapi.testclient import TestClient            # noqa: E402

from app.main import app, pool                       # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as client:                  # "with" runs the start-up, which creates the tables
        yield client


@pytest.fixture
def db(client):
    with pool.connection() as db:
        db.execute("TRUNCATE messages, unknown_devices")
        db.commit()
        db.autocommit = True                         # See what the API saves straight away
        yield db
        db.autocommit = False
