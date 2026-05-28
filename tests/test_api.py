from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_analyze_empty_text():
    response = client.post("/analyze", json={"text": ""})
    assert response.status_code == 422  # validation error from Pydantic


def test_batch_analyze_validation():
    response = client.post("/batch-analyze", json={"texts": ["", "  "]})
    assert response.status_code == 422


def test_batch_analyze_duplicate_counts_length_mismatch():
    response = client.post(
        "/batch-analyze",
        json={"texts": ["a", "b"], "duplicate_counts": [1]},
    )
    assert response.status_code == 400

