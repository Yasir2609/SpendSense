"""FastAPI application entrypoint for the SpendSense backend."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.ai import router as ai_router
from app.api.routes.claims import router as claims_router
from app.api.routes.upload import router as upload_router
from app.core.config import settings
from app.database.connection import init_db
from app.utils.helpers import build_response


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize shared database tables on application startup."""
    init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload_router)
app.include_router(ai_router)
app.include_router(claims_router)


@app.get("/health")
def health_check() -> dict:
    """Basic root health check endpoint."""
    return build_response(
        success=True,
        message="SpendSense API is running",
        data={"status": "ok", "llm_provider": settings.LLM_PROVIDER},
    )


@app.get(f"{settings.API_V1_PREFIX}/health")
def api_v1_health_check() -> dict:
    """Versioned API health check endpoint."""
    return build_response(
        success=True,
        message="SpendSense API v1 is healthy",
        data={"status": "ok", "llm_provider": settings.LLM_PROVIDER},
    )
