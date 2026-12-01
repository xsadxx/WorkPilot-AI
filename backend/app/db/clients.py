import redis
import urllib3
from minio import Minio
from urllib.request import urlopen

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.core.config import Settings, get_settings


def create_db_engine(settings: Settings | None = None) -> Engine:
    current = settings or get_settings()
    return create_engine(current.database_url, pool_pre_ping=True, connect_args={"connect_timeout": 2})


def check_mysql(settings: Settings | None = None) -> tuple[bool, str]:
    try:
        with create_db_engine(settings).connect() as connection:
            connection.execute(text("SELECT 1"))
        return True, "connected"
    except Exception as exc:
        return False, str(exc)


def check_redis(settings: Settings | None = None) -> tuple[bool, str]:
    current = settings or get_settings()
    try:
        client = redis.Redis.from_url(current.redis_url, socket_connect_timeout=2)
        return (True, "connected") if client.ping() else (False, "ping failed")
    except Exception as exc:
        return False, str(exc)


def check_minio(settings: Settings | None = None) -> tuple[bool, str]:
    current = settings or get_settings()
    try:
        client = Minio(
            current.minio_endpoint,
            access_key=current.minio_access_key,
            secret_key=current.minio_secret_key,
            secure=current.minio_secure,
            http_client=urllib3.PoolManager(timeout=2),
        )
        client.list_buckets()
        return True, "connected"
    except Exception as exc:
        return False, str(exc)


def check_qdrant(settings: Settings | None = None) -> tuple[bool, str]:
    current = settings or get_settings()
    try:
        urlopen(f"{current.qdrant_url.rstrip('/')}/readyz", timeout=2).close()
        return True, "connected"
    except Exception as exc:
        return False, str(exc)
