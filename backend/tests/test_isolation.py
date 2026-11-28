import pytest
import sqlalchemy

from app.config import get_settings
from app.db import get_engine
from app.storage import get_s3_client
from tests import conftest


def test_tests_use_their_own_database() -> None:
    assert get_settings().postgres_db == "moments_test"
    with get_engine().connect() as connection:
        assert connection.execute(sqlalchemy.text("SELECT current_database()")).scalar_one() == "moments_test"


def test_tests_use_their_own_bucket() -> None:
    assert get_settings().s3_bucket == "moments-test"
    get_s3_client().head_bucket(Bucket="moments-test")


def test_cleanup_refuses_to_touch_the_application_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "s3_bucket", "moments")
    with pytest.raises(RuntimeError, match="tests must use"):
        conftest._empty_library()
    monkeypatch.setattr(get_settings(), "s3_bucket", "moments-test")
    monkeypatch.setattr(get_settings(), "postgres_db", "moments")
    with pytest.raises(RuntimeError, match="tests must use"):
        conftest.require_test_targets()
