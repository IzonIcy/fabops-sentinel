"""gzip middleware tests — compressed API responses"""

import main
import pytest
from database.db import init_db
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    init_db()
    with TestClient(main.app) as test_client:
        yield test_client


def _seed_completed_job(client):
    machine = client.post(
        "/api/machines",
        json={"name": "Gzip Printer", "machine_type": "3d_printer"},
    ).json()
    job = client.post(
        "/api/jobs",
        json={"machine_id": machine["id"], "job_name": "Gzip Benchy"},
    ).json()
    client.post(f"/api/seed/demo/{job['id']}")
    client.patch(f"/api/jobs/{job['id']}/status?status=completed")
    return job


def test_large_api_responses_are_gzipped(client):
    job = _seed_completed_job(client)

    res = client.get("/api/reports", headers={"Accept-Encoding": "gzip"})

    assert res.status_code == 200
    assert res.headers.get("content-encoding") == "gzip"
    assert any(report["job_id"] == job["id"] for report in res.json())


def test_small_responses_stay_uncompressed(client):
    res = client.get("/api/health", headers={"Accept-Encoding": "gzip"})

    assert res.status_code == 200
    assert "content-encoding" not in res.headers
