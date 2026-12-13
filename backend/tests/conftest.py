"""shared fixtures for the api tests (fresh db + TestClient)"""

import pytest
from database.db import DB_PATH, init_db
from fastapi.testclient import TestClient

# fresh db before importing main so the app sees clean tables
if DB_PATH.exists():
    DB_PATH.unlink()

from main import app


@pytest.fixture()
def client():
    init_db()
    with TestClient(app) as test_client:
        yield test_client
