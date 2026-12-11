"""Smoke tests for application startup and health endpoints."""

from fastapi.testclient import TestClient


def test_root_health_endpoint_returns_ok(client: TestClient) -> None:
    """Root /health endpoint should return 200 OK."""
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "Aangan Voice AI"
    assert payload["environment"] == "test"


def test_v1_health_endpoint_returns_ok(client: TestClient) -> None:
    """Versioned /api/v1/health endpoint should return 200 OK."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "not_checked"
