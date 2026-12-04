"""Main FastAPI application entry point for SpendSense."""

import logging
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.api.routes import claims, dashboard  # noqa: E402

logger = logging.getLogger(__name__)

app = FastAPI(
    title="SpendSense API",
    description="Expense Claim Analyser backend API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Member 2: Spend Dashboard routes (/api/v1/dashboard/*)
app.include_router(dashboard.router)

# Member 3: Claims Explorer routes (/api/v1/claims/*)
app.include_router(claims.router, prefix="/api/v1")

# Member 4: Policy Review routes (/api/v1/policy/*, /api/v1/claims/{claim_id}/approve|reject)
try:
    from backend.app.api.routes import policy  # noqa: E402

    app.include_router(policy.router)
except TypeError as exc:
    logger.warning(
        "Skipping policy router on Python < 3.10 (%s). Run with Python 3.10+ for Policy Review routes.",
        exc,
    )


@app.get("/health")
def health_check() -> dict[str, object]:
    """Basic health check endpoint."""
    return {"success": True, "message": "SpendSense API is running", "data": {"status": "ok"}}
