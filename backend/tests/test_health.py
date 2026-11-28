import pytest
from fastapi.testclient import TestClient

from app import health
from app.main import app


def test_health_ok_with_no_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health, "CHECKS", {})
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {}}


def test_health_reports_passing_check(monkeypatch: pytest.MonkeyPatch) -> None:
    def passing() -> None:
        return None

    monkeypatch.setattr(health, "CHECKS", {"example": passing})
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"example": {"status": "ok"}}}


def test_health_reports_failing_check(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing() -> None:
        raise ConnectionError("secret text")

    def passing() -> None:
        return None

    monkeypatch.setattr(health, "CHECKS", {"example": failing, "other": passing})
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "checks": {
            "example": {"status": "error", "detail": "ConnectionError"},
            "other": {"status": "ok"},
        },
    }
    assert "secret text" not in response.text
