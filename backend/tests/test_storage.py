import uuid

import boto3
import pytest
from botocore.config import Config
from fastapi.testclient import TestClient

import app.main as main
import app.storage as storage


def test_ensure_bucket_is_idempotent() -> None:
    storage.ensure_bucket()
    storage.ensure_bucket()
    storage.get_s3_client().head_bucket(Bucket=storage.get_settings().s3_bucket)


def test_ensure_bucket_creates_missing_bucket(monkeypatch: pytest.MonkeyPatch) -> None:
    name = f"moments-test-{uuid.uuid4().hex[:8]}"
    changed = storage.get_settings().model_copy(update={"s3_bucket": name})
    monkeypatch.setattr(storage, "get_settings", lambda: changed)
    try:
        storage.ensure_bucket()
        storage.get_s3_client().head_bucket(Bucket=name)
    finally:
        storage.get_s3_client().delete_bucket(Bucket=name)


def test_object_round_trip() -> None:
    key = f"tests/{uuid.uuid4().hex}.txt"
    bucket = storage.get_settings().s3_bucket
    try:
        storage.get_s3_client().put_object(Bucket=bucket, Key=key, Body=b"hello")
        body = storage.get_s3_client().get_object(Bucket=bucket, Key=key)["Body"].read()
        assert body == b"hello"
    finally:
        storage.get_s3_client().delete_object(Bucket=bucket, Key=key)


def test_health_reports_storage_ok() -> None:
    client = TestClient(main.app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": {"status": "ok"}, "storage": {"status": "ok"}}}


def test_health_reports_storage_error_when_unreachable(monkeypatch: pytest.MonkeyPatch) -> None:
    unreachable = boto3.client(
        "s3",
        endpoint_url="http://127.0.0.1:1",
        aws_access_key_id="nobody",
        aws_secret_access_key="nothing",
        region_name="us-east-1",
        config=Config(
            s3={"addressing_style": "path"},
            connect_timeout=3,
            read_timeout=5,
            retries={"total_max_attempts": 1},
        ),
    )
    monkeypatch.setattr(storage, "get_s3_client", lambda: unreachable)
    client = TestClient(main.app)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["status"] == "degraded"
    assert response.json()["checks"]["storage"] == {"status": "error", "detail": "EndpointConnectionError"}
    assert response.json()["checks"]["database"] == {"status": "ok"}


def test_health_reports_storage_error_when_bucket_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    name = f"moments-test-{uuid.uuid4().hex[:8]}"
    changed = storage.get_settings().model_copy(update={"s3_bucket": name})
    monkeypatch.setattr(storage, "get_settings", lambda: changed)
    client = TestClient(main.app)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["checks"]["storage"] == {"status": "error", "detail": "ClientError"}


def test_startup_calls_ensure_bucket(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    monkeypatch.setattr(main, "ensure_bucket", lambda: calls.append(1))
    with TestClient(main.app):
        pass
    assert calls == [1]
