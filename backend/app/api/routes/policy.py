"""FastAPI router for Member 4: Policy Review (/api/v1)."""

from typing import List, Optional

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from backend.app.schemas.review import (
    ApiResponse,
    FlaggedClaim,
    PolicyRule,
    PolicySummary,
    ReviewActionRequest,
    ReviewStatus,
)
from backend.app.services.policy_service import load_policy_rules
from backend.app.services.review_service import ReviewRuleError, ReviewService

router = APIRouter(prefix="/api/v1", tags=["Policy Review"])

_review_service = ReviewService()


def _error_response(exc: ReviewRuleError) -> JSONResponse:
    """Return a consistent ApiResponse error payload without exposing stack traces."""
    return JSONResponse(
        status_code=exc.status_code,
        content=ApiResponse[None](success=False, message=exc.message, data=None).model_dump(),
    )


@router.get("/policy/rules", response_model=ApiResponse[List[PolicyRule]])
def get_policy_rules() -> ApiResponse[List[PolicyRule]]:
    """Return all expense policy rules loaded from expense_policy.csv."""
    rules, _ = load_policy_rules()
    return ApiResponse(
        success=True,
        message="Policy rules retrieved successfully",
        data=rules,
    )


@router.get("/policy/summary", response_model=ApiResponse[PolicySummary])
def get_policy_summary() -> ApiResponse[PolicySummary] | JSONResponse:
    """Return Pending / Approved / Rejected and flag counts."""
    try:
        summary = _review_service.get_summary()
        return ApiResponse(
            success=True,
            message="Policy summary retrieved successfully",
            data=summary,
        )
    except ReviewRuleError as exc:
        return _error_response(exc)


@router.get("/policy/flags", response_model=ApiResponse[List[FlaggedClaim]])
def get_policy_flags(
    status: Optional[ReviewStatus] = Query(default=None),
    rule_code: Optional[str] = Query(default=None),
) -> ApiResponse[List[FlaggedClaim]] | JSONResponse:
    """Return flagged claims with violation reasons and persisted review status."""
    try:
        flagged = _review_service.list_flagged_claims(
            status_filter=status,
            rule_filter=rule_code,
        )
        return ApiResponse(
            success=True,
            message="Flagged claims retrieved successfully",
            data=flagged,
        )
    except ReviewRuleError as exc:
        return _error_response(exc)


@router.get("/policy/claims/{claim_id}", response_model=ApiResponse[FlaggedClaim])
def get_claim_policy_detail(claim_id: str) -> ApiResponse[FlaggedClaim] | JSONResponse:
    """Return policy flags and review status for a single claim."""
    try:
        detail = _review_service.get_claim_flags(claim_id)
        return ApiResponse(
            success=True,
            message="Claim policy detail retrieved successfully",
            data=detail,
        )
    except ReviewRuleError as exc:
        return _error_response(exc)


@router.post("/claims/{claim_id}/approve", response_model=ApiResponse[FlaggedClaim])
def approve_claim(
    claim_id: str,
    payload: ReviewActionRequest,
) -> ApiResponse[FlaggedClaim] | JSONResponse:
    """Approve a claim after enforcing duplicate and high-value comment rules."""
    try:
        updated = _review_service.submit_review(
            claim_id=claim_id,
            status=ReviewStatus.APPROVED,
            comment=payload.comment,
        )
        return ApiResponse(
            success=True,
            message=f"Claim {claim_id} approved successfully",
            data=updated,
        )
    except ReviewRuleError as exc:
        return _error_response(exc)


@router.post("/claims/{claim_id}/reject", response_model=ApiResponse[FlaggedClaim])
def reject_claim(
    claim_id: str,
    payload: ReviewActionRequest,
) -> ApiResponse[FlaggedClaim] | JSONResponse:
    """Reject a claim after verifying a reviewer comment is provided."""
    try:
        updated = _review_service.submit_review(
            claim_id=claim_id,
            status=ReviewStatus.REJECTED,
            comment=payload.comment,
        )
        return ApiResponse(
            success=True,
            message=f"Claim {claim_id} rejected successfully",
            data=updated,
        )
    except ReviewRuleError as exc:
        return _error_response(exc)


@router.post("/claims/{claim_id}/reset", response_model=ApiResponse[FlaggedClaim])
def reset_claim_review(claim_id: str) -> ApiResponse[FlaggedClaim] | JSONResponse:
    """Reset a claim's review status back to Pending and clear its comment."""
    try:
        updated = _review_service.submit_review(
            claim_id=claim_id,
            status=ReviewStatus.PENDING,
            comment="",
        )
        return ApiResponse(
            success=True,
            message=f"Claim {claim_id} reset to Pending",
            data=updated,
        )
    except ReviewRuleError as exc:
        return _error_response(exc)


@router.post("/policy/reset-all", response_model=ApiResponse[dict])
def reset_all_claim_reviews() -> ApiResponse[dict] | JSONResponse:
    """Reset all reviewed claims back to Pending and clear saved comments."""
    try:
        reset_count = _review_service.reset_all_reviews()
        return ApiResponse(
            success=True,
            message=f"Reset {reset_count} review(s) to Pending",
            data={"reset_count": reset_count},
        )
    except ReviewRuleError as exc:
        return _error_response(exc)
