from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
import sqlalchemy
from sqlalchemy.exc import IntegrityError

from app.db import get_engine


def test_database_is_at_head() -> None:
    with get_engine().connect() as connection:
        value = connection.execute(sqlalchemy.text("SELECT version_num FROM alembic_version")).scalar_one()
    assert value == ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()


def test_jobs_table_has_expected_columns() -> None:
    columns = sqlalchemy.inspect(get_engine()).get_columns("jobs")
    assert [column["name"] for column in columns] == ["id", "kind", "payload", "status", "attempts", "max_attempts", "run_after", "locked_at", "locked_by", "last_error", "created_at", "updated_at"]


def test_jobs_index_exists() -> None:
    indexes = sqlalchemy.inspect(get_engine()).get_indexes("jobs")
    index = next((i for i in indexes if i["name"] == "ix_jobs_status_run_after"), None)
    assert index is not None
    assert index["column_names"] == ["status", "run_after"]


def test_jobs_row_gets_defaults() -> None:
    with get_engine().connect() as connection:
        row = connection.execute(sqlalchemy.text("INSERT INTO jobs (kind) VALUES ('example') RETURNING status, attempts, max_attempts, payload, locked_at, created_at")).one()
    assert row[0] == "queued"
    assert row[1] == 0
    assert row[2] == 3
    assert row[3] == {}
    assert row[4] is None
    assert row[5] is not None


def test_jobs_status_must_be_known() -> None:
    with get_engine().connect() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(sqlalchemy.text("INSERT INTO jobs (kind, status) VALUES ('example', 'bogus')"))
