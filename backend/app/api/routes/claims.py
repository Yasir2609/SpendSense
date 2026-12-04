"""API routes for claim category updates (and shared claims router)."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.connection import get_db
from app.database.repository import (
    claim_to_schema,
    get_all_claims,
    get_all_policy_rules,
    get_claim_by_id,
    update_claim_category,
)
from app.schemas.claim import ClaimCategoryUpdateRequest
from app.services.ai_service import get_allowed_categories
from app.utils.helpers import build_response
from backend.app.services.review_service import ReviewService

router = APIRouter(prefix=settings.API_V1_PREFIX, tags=["Claims"])


@router.get("/claims")
def list_claims(db: Session = Depends(get_db)):
    """Return the shared SQLite claims for the dashboard and claims explorer."""
    try:
        items = [claim_to_schema(claim).model_dump() for claim in get_all_claims(db)]
        decisions = ReviewService().get_all_decisions()
        for item in items:
            decision = decisions.get(item["claim_id"])
            if decision is not None:
                item["review_status"] = decision.status.value
                item["reviewer_comment"] = decision.comment
        return build_response(
            success=True,
            message="Claims retrieved successfully",
            data={"claims": items},
        )
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_response(
                success=False,
                message="Failed to retrieve claims from the database.",
                data={},
            ),
        )


@router.post("/claims/{claim_id}/category")
def save_claim_category(
    claim_id: str,
    payload: ClaimCategoryUpdateRequest,
    db: Session = Depends(get_db),
):
    """Persist a reviewer-accepted or edited category for an existing claim."""
    try:
        existing_claim = get_claim_by_id(db, claim_id)
        if existing_claim is None:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=build_response(
                    success=False,
                    message=f"Claim '{claim_id}' was not found.",
                    data={},
                ),
            )

        allowed_categories = get_allowed_categories(
            get_all_claims(db),
            get_all_policy_rules(db),
        )
        canonical_map = {cat.lower(): cat for cat in allowed_categories}
        chosen = payload.category.strip()
        canonical_category = canonical_map.get(chosen.lower())

        if canonical_category is None:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content=build_response(
                    success=False,
                    message=f"Category '{chosen}' is not in the supported categories list.",
                    data={"allowed_categories": allowed_categories},
                ),
            )

        updated = update_claim_category(db, claim_id, canonical_category)
        return build_response(
            success=True,
            message=f"Category updated for claim {claim_id}",
            data=claim_to_schema(updated).model_dump(),
        )
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_response(
                success=False,
                message="Failed to update claim category.",
                data={},
            ),
        )
