import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

import app.db as db
from app.main import app


def test_check_database_passes() -> None:
    db.check_database()


def test_health_reports_database_ok() -> None:
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["checks"]["database"] == {"status": "ok"}


def test_health_reports_database_error_when_unreachable(monkeypatch: pytest.MonkeyPatch) -> None:
    unreachable = create_engine(
        URL.create(drivername="postgresql+psycopg", username="nobody", password="nothing", host="127.0.0.1", port=1, database="nothing"),
        connect_args={"connect_timeout": 3},
    )
    monkeypatch.setattr(db, "get_engine", lambda: unreachable)
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["status"] == "degraded"
    assert response.json()["checks"]["database"] == {"status": "error", "detail": "OperationalError"}
    assert "nothing" not in response.text
