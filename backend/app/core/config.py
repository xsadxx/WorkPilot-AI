from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "WorkPilot AI"
    app_env: str = "development"
    app_secret_key: str = "change-this-development-secret"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000

    database_url: str = "mysql+pymysql://workpilot:workpilot_dev_password@localhost:13306/workpilot"
    redis_url: str = "redis://localhost:16379/0"

    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_secure: bool = False
    minio_bucket: str = "workpilot"

    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "workpilot_documents"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
