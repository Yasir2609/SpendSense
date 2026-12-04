"""FastAPI routes for Screen 3: Claims Explorer."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query

from backend.app.schemas.claims_explorer import ClaimListResponse, ClaimOut
from backend.app.services.claim_query_service import (
    filter_claims,
    load_claims_from_sqlite_or_csv,
    resolve_sqlite_path,
    sort_claims,
)

router = APIRouter(prefix="/claims", tags=["Claims Explorer"])

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CLAIMS_CSV = REPO_ROOT / "P1_SpendSense_Data" / "expense_claims.csv"
DEFAULT_POLICY_CSV = REPO_ROOT / "P1_SpendSense_Data" / "expense_policy.csv"


def _get_all_claims():
    """Load claims from shared SQLite store (Yasir claims + Adithya reviews) with CSV fallback."""
    db_path = resolve_sqlite_path(REPO_ROOT)
    claims, _ = load_claims_from_sqlite_or_csv(
        db_path=db_path,
        claims_csv_path=DEFAULT_CLAIMS_CSV,
        policy_csv_path=DEFAULT_POLICY_CSV,
    )
    return claims


@router.get("", response_model=ClaimListResponse)
def list_claims(
    search: Optional[str] = Query(default=None, description="Search employee, merchant, claim ID, or description"),
    department: Optional[List[str]] = Query(default=None),
    category: Optional[List[str]] = Query(default=None),
    month: Optional[List[str]] = Query(default=None),
    payment_mode: Optional[List[str]] = Query(default=None),
    flag_filter: str = Query(default="All"),
    review_status: Optional[List[str]] = Query(default=None),
    sort_by: str = Query(default="claim_date"),
    sort_order: str = Query(default="desc"),
) -> ClaimListResponse:
    """Return filtered and sorted claims for Claims Explorer."""
    all_claims = _get_all_claims()
    filtered = filter_claims(
        all_claims,
        search=search,
        departments=department,
        categories=category,
        months=month,
        payment_modes=payment_mode,
        flag_filter=flag_filter,
        review_statuses=review_status,
    )
    sorted_claims = sort_claims(
        filtered,
        sort_by=sort_by,
        descending=(sort_order.lower() != "asc"),
    )

    return ClaimListResponse(
        total=len(all_claims),
        filtered_count=len(sorted_claims),
        total_amount_inr=sum(int(c["amount_inr"]) for c in sorted_claims),
        flagged_count=sum(1 for c in sorted_claims if c["is_flagged"]),
        duplicate_count=sum(1 for c in sorted_claims if c["is_duplicate"]),
        uncategorised_count=sum(1 for c in sorted_claims if not c["category"]),
        claims=[ClaimOut(**c) for c in sorted_claims],
    )


@router.get("/{claim_id}", response_model=ClaimOut)
def get_claim_detail(claim_id: str) -> ClaimOut:
    """Return full details and policy/duplicate flags for a single claim."""
    target = claim_id.strip().upper()
    for claim in _get_all_claims():
        if claim["claim_id"].upper() == target:
            return ClaimOut(**claim)
    raise HTTPException(status_code=404, detail=f"Claim '{claim_id}' not found")
