"""The backend's settings, read from environment variables."""
import functools

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """The backend's settings.

    One field per environment variable; the variable's name is the field's name in capitals
    (`POSTGRES_USER` fills `postgres_user`). Fields without a default must be set, and Docker
    Compose sets them from `.env.example` and `.env`. Other environment variables in the
    container are ignored. `upload_part_size_bytes` is the size of one part of an upload
    (16 MiB); every part except the last has exactly this size. `transcribe_model_dir` is the
    folder of the speech model, which the backend image carries, and `transcribe_threads` the
    number of CPU threads the model may use.
    """
    model_config = SettingsConfigDict(extra="ignore")

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "db"
    postgres_port: int = 5432
    rustfs_access_key: str
    rustfs_secret_key: str
    s3_endpoint_url: str = "http://storage:9000"
    s3_bucket: str = "moments"
    s3_region: str = "us-east-1"
    upload_part_size_bytes: int = 16 * 1024 * 1024
    transcribe_model_dir: str = "/opt/whisper/base"
    transcribe_threads: int = 4

    @property
    def database_url(self) -> URL:
        """Return the SQLAlchemy URL for the database, for the psycopg 3 driver.

        It is built with `URL.create` so that special characters in the password need no
        escaping.
        """
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@functools.lru_cache
def get_settings() -> Settings:
    """Return the settings, read once per process and then reused.

    A test that wants other values must set the environment variables before the first call.
    """
    return Settings()
