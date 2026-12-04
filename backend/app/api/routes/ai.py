"""API routes for AI-powered expense features (auto-categorisation)."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.connection import get_db
from app.database.repository import (
    get_all_claims,
    get_all_policy_rules,
    get_missing_category_claims,
)
from app.services.ai_service import (
    AIServiceError,
    get_allowed_categories,
    suggest_missing_categories,
)
from app.utils.helpers import build_response

router = APIRouter(prefix=settings.API_V1_PREFIX, tags=["AI"])


@router.post("/ai/categorise")
def categorise_missing_claims(db: Session = Depends(get_db)):
    """Suggest categories for claims with missing categories using the configured LLM."""
    try:
        all_claims = get_all_claims(db)
        policy_rules = get_all_policy_rules(db)
        missing_claims = get_missing_category_claims(db)
        allowed_categories = get_allowed_categories(all_claims, policy_rules)

        if not missing_claims:
            return build_response(
                success=True,
                message="No claims with missing categories found",
                data={
                    "provider": None,
                    "allowed_categories": allowed_categories,
                    "suggestions": [],
                },
            )

        result = suggest_missing_categories(missing_claims, allowed_categories)
        return build_response(
            success=True,
            message=f"Generated category suggestions for {len(missing_claims)} claim(s)",
            data=result,
        )
    except AIServiceError as exc:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content=build_response(
                success=False,
                message=str(exc),
                data={},
            ),
        )
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_response(
                success=False,
                message="Failed to generate AI category suggestions.",
                data={},
            ),
        )
