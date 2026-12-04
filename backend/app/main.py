"""Main FastAPI application entry point for SpendSense."""

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.api.routes import policy  # noqa: E402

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

# Member 4: Policy Review routes (/api/v1/policy/*, /api/v1/claims/{claim_id}/approve|reject)
app.include_router(policy.router)


@app.get("/health")
def health_check() -> dict[str, object]:
    """Basic health check endpoint."""
    return {"success": True, "message": "SpendSense API is running", "data": {"status": "ok"}}
