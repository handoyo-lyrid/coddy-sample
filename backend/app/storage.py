import functools

import boto3
import botocore.client
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import get_settings


@functools.lru_cache
def get_s3_client() -> botocore.client.BaseClient:
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.rustfs_access_key,
        aws_secret_access_key=settings.rustfs_secret_key,
        region_name=settings.s3_region,
        config=Config(
            s3={"addressing_style": "path"},
            connect_timeout=3,
            read_timeout=5,
            retries={"total_max_attempts": 1},
        ),
    )


def ensure_bucket() -> None:
    bucket = get_settings().s3_bucket
    try:
        get_s3_client().head_bucket(Bucket=bucket)
    except ClientError as exc:
        if exc.response["Error"]["Code"] in ("404", "NoSuchBucket"):
            get_s3_client().create_bucket(Bucket=bucket)
        else:
            raise


def check_storage() -> None:
    get_s3_client().head_bucket(Bucket=get_settings().s3_bucket)
