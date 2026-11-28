import functools

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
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

    @property
    def database_url(self) -> URL:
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
    return Settings()
