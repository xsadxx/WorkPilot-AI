from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.auth import router as auth_router
from app.api.models import router as models_router
from app.api.conversations import router as conversations_router
from app.api.agents import router as agents_router
from app.api.agents import tools_router
from app.core.config import get_settings

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0", description="Personal AI work platform API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(health_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(models_router, prefix="/api")
app.include_router(conversations_router, prefix="/api")
app.include_router(agents_router, prefix="/api")
app.include_router(tools_router, prefix="/api")


@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    return {"service": settings.app_name, "docs": "/docs", "health": "/api/health"}
