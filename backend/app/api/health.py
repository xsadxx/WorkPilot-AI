from fastapi import APIRouter

from app.core.config import get_settings
from app.db.clients import check_minio, check_mysql, check_qdrant, check_redis

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", summary="Check API and infrastructure dependencies")
def health_check() -> dict:
    settings = get_settings()
    checks = {
        "mysql": check_mysql(settings),
        "redis": check_redis(settings),
        "minio": check_minio(settings),
        "qdrant": check_qdrant(settings),
    }
    dependencies = {name: {"ok": ok, "detail": detail} for name, (ok, detail) in checks.items()}
    return {"status": "ok" if all(ok for ok, _ in checks.values()) else "degraded", "service": settings.app_name, "environment": settings.app_env, "dependencies": dependencies}
