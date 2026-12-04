"""FastAPI application entrypoint for SpendSense."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import ai, ask, claims, upload
from app.database.connection import init_db
from backend.app.api.routes import dashboard, policy
from app.core.config import settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize the local database before serving requests."""
    init_db()
    yield


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

for router in (upload.router, claims.router, ai.router, ask.router, dashboard.router, policy.router):
    app.include_router(router)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Expose a small health check for local startup verification."""
    return {"status": "ok"}
