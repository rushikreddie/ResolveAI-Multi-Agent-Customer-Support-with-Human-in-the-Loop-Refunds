"""Build AWS Bedrock clients from .env settings (no terminal exports needed)."""
from functools import lru_cache

import boto3
from botocore.config import Config

from app.config import settings

_RETRY_CONFIG = Config(retries={"max_attempts": 5, "mode": "adaptive"})


@lru_cache(maxsize=1)
def bedrock_runtime_client():
    kwargs = {"region_name": settings.aws_region, "config": _RETRY_CONFIG}
    if settings.aws_access_key_id and settings.aws_secret_access_key:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
        if settings.aws_session_token:
            kwargs["aws_session_token"] = settings.aws_session_token
    elif settings.aws_access_key_id or settings.aws_secret_access_key:
        raise ValueError("Set both AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY in .env")
    return boto3.client("bedrock-runtime", **kwargs)