"""FastAPI routes for Screen 3: Claims Explorer."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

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


def _overlay_from_policy_review_service(claims: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Overlay Member 4 ReviewService decisions and flags directly when available."""
    try:
        from backend.app.services.review_service import ReviewService
    except Exception:
        return claims

    try:
        service = ReviewService(
            claims_csv_path=DEFAULT_CLAIMS_CSV,
            policy_csv_path=DEFAULT_POLICY_CSV,
        )
        decisions = service.get_all_decisions()
        flagged_list = service.list_flagged_claims()
    except Exception:
        return claims

    flagged_by_id = {item.claim.claim_id: item for item in flagged_list}
    merged: List[Dict[str, Any]] = []
    for claim in claims:
        item = dict(claim)
        cid = item["claim_id"]

        decision = decisions.get(cid)
        if decision is not None:
            item["review_status"] = decision.status.value
            item["review_comment"] = decision.comment

        flagged_entry = flagged_by_id.get(cid)
        if flagged_entry is not None:
            item["review_status"] = flagged_entry.review.status.value
            item["review_comment"] = flagged_entry.review.comment
            converted_flags = [
                {
                    "code": f.rule_code,
                    "reason": f.reason,
                    "severity": "high" if f.severity == "high" else "medium",
                    "related_claim_ids": list(item.get("duplicate_of") or [])
                    if f.rule_code == "DUPLICATE"
                    else [],
                }
                for f in flagged_entry.flags
            ]
            if converted_flags:
                item["flags"] = converted_flags
                item["is_flagged"] = True
                item["is_duplicate"] = any(f["code"] == "DUPLICATE" for f in converted_flags)

        merged.append(item)
    return merged


def _get_all_claims() -> List[Dict[str, Any]]:
    """Load claims from shared SQLite store and overlay Member 4 ReviewService decisions."""
    db_path = resolve_sqlite_path(REPO_ROOT)
    claims, _ = load_claims_from_sqlite_or_csv(
        db_path=db_path,
        claims_csv_path=DEFAULT_CLAIMS_CSV,
        policy_csv_path=DEFAULT_POLICY_CSV,
    )
    return _overlay_from_policy_review_service(claims)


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
