"""Frontend data loading, formatting, and table helpers for Screen 3: Claims Explorer."""

from __future__ import annotations

import csv
import html
import io
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from dotenv import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.services.claim_query_service import (  # noqa: E402
    enrich_claims_with_flags,
    filter_claims,
    load_claims_from_sqlite_or_csv,
    load_policy_limits,
    normalize_claim_record,
    resolve_sqlite_path,
    sort_claims,
)

DEFAULT_CLAIMS_CSV = REPO_ROOT / "P1_SpendSense_Data" / "expense_claims.csv"
DEFAULT_POLICY_CSV = REPO_ROOT / "P1_SpendSense_Data" / "expense_policy.csv"


def format_display_date(iso_date: str) -> str:
    """Format YYYY-MM-DD as '29 Nov 2026' to match the SpendSense UI."""
    raw = str(iso_date or "").strip()
    if not raw:
        return ""
    try:
        dt = datetime.strptime(raw[:10], "%Y-%m-%d")
        return dt.strftime("%d %b %Y")
    except ValueError:
        return raw


def escape_html(text: Any) -> str:
    """Safely escape text before rendering inside custom HTML blocks."""
    return html.escape(str(text or ""), quote=True)


def format_inr(amount: int) -> str:
    """Format an integer amount using Indian Rupee grouping (e.g. ₹32,500)."""
    sign = "-" if amount < 0 else ""
    digits = str(abs(int(amount)))
    if len(digits) <= 3:
        return f"{sign}₹{digits}"
    last_three = digits[-3:]
    rest = digits[:-3]
    groups: List[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    formatted_rest = ",".join(reversed(groups))
    return f"{sign}₹{formatted_rest},{last_three}"


def _try_load_from_api(api_base_url: str) -> Optional[List[Dict[str, Any]]]:
    """Attempt to fetch claims from the FastAPI backend (/api/v1/claims first per main.py)."""
    base = api_base_url.rstrip("/")
    for endpoint in (f"{base}/api/v1/claims", f"{base}/claims", f"{base}/api/claims"):
        try:
            resp = requests.get(endpoint, timeout=1.5)
            if resp.status_code != 200:
                continue
            payload = resp.json()
            items = payload.get("claims") if isinstance(payload, dict) else payload
            if isinstance(items, list) and items:
                normalized = [normalize_claim_record(item) for item in items]
                if any("flags" not in item for item in items):
                    limits, high_limit = load_policy_limits(DEFAULT_POLICY_CSV)
                    return enrich_claims_with_flags(
                        normalized, limits=limits, high_value_limit=high_limit
                    )
                return normalized
        except (requests.RequestException, ValueError, TypeError):
            continue
    return None


def _overlay_policy_reviews_from_api(
    claims: List[Dict[str, Any]],
    api_base_url: str,
) -> Tuple[List[Dict[str, Any]], bool]:
    """Overlay Member 4's GET /api/v1/policy/flags decisions, comments, and flags."""
    base = api_base_url.rstrip("/")
    try:
        resp = requests.get(f"{base}/api/v1/policy/flags", timeout=1.5)
        if resp.status_code != 200:
            return claims, False
        payload = resp.json()
        items = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            return claims, False
    except (requests.RequestException, ValueError, TypeError):
        return claims, False

    by_id: Dict[str, Dict[str, Any]] = {}
    for entry in items:
        if not isinstance(entry, dict):
            continue
        claim_obj = entry.get("claim") if isinstance(entry.get("claim"), dict) else entry
        cid = str(claim_obj.get("claim_id") or "").strip()
        if cid:
            by_id[cid] = entry

    if not by_id:
        return claims, False

    updated: List[Dict[str, Any]] = []
    for claim in claims:
        item = dict(claim)
        entry = by_id.get(item["claim_id"])
        if entry is not None:
            review = entry.get("review") if isinstance(entry.get("review"), dict) else entry
            status_val = review.get("status") or review.get("review_status")
            comment_val = review.get("comment") if "comment" in review else review.get("review_comment")
            if status_val:
                item["review_status"] = str(status_val).strip()
            if comment_val is not None:
                item["review_comment"] = str(comment_val).strip()

            api_flags = entry.get("flags")
            if isinstance(api_flags, list) and api_flags:
                normalized_flags = [
                    {
                        "code": str(f.get("code") or f.get("rule_code") or "FLAG").strip(),
                        "rule_code": str(f.get("rule_code") or f.get("code") or "FLAG").strip(),
                        "reason": str(f.get("reason") or "").strip(),
                        "severity": str(f.get("severity") or "medium").strip().lower(),
                        "related_claim_ids": list(f.get("related_claim_ids") or []),
                    }
                    for f in api_flags
                    if isinstance(f, dict)
                ]
                item["flags"] = normalized_flags
                item["is_flagged"] = len(normalized_flags) > 0
                item["is_duplicate"] = any(
                    f["code"] in ("DUPLICATE", "DUPLICATE_CLAIM") for f in normalized_flags
                )
        updated.append(item)
    return updated, True


def load_claims_data(api_base_url: Optional[str] = None) -> Tuple[List[Dict[str, Any]], str]:
    """Load claims from Backend API (/api/v1/claims) -> Shared SQLite -> CSV Data Pack fallback."""
    resolved_api = (api_base_url or os.getenv("API_BASE_URL") or "http://127.0.0.1:8000").strip()
    api_claims = _try_load_from_api(resolved_api)
    if api_claims is not None:
        synced_claims, synced_policy_api = _overlay_policy_reviews_from_api(api_claims, resolved_api)
        if not synced_policy_api:
            db_path = resolve_sqlite_path(REPO_ROOT)
            from backend.app.services.claim_query_service import overlay_policy_reviews  # noqa: E402

            synced_claims = overlay_policy_reviews(synced_claims, db_path)
        return synced_claims, f"Live Backend API ({resolved_api})"

    db_path = resolve_sqlite_path(REPO_ROOT)
    claims, source_label = load_claims_from_sqlite_or_csv(
        db_path=db_path,
        claims_csv_path=DEFAULT_CLAIMS_CSV,
        policy_csv_path=DEFAULT_POLICY_CSV,
    )

    claims, synced_policy_api = _overlay_policy_reviews_from_api(claims, resolved_api)
    if synced_policy_api:
        source_label = f"{source_label} + Policy API"
    return claims, source_label


def get_filter_options(claims: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    """Extract sorted unique values for filter dropdowns."""
    departments = sorted({c["department"] for c in claims if c.get("department")})
    categories = sorted({(c.get("category") or "").strip() or "(Uncategorised)" for c in claims})
    months = sorted({str(c.get("claim_date", ""))[:7] for c in claims if len(str(c.get("claim_date", ""))) >= 7})
    payment_modes = sorted({c["payment_mode"] for c in claims if c.get("payment_mode")})
    base_statuses = {"Pending", "Approved", "Rejected"}
    dynamic_statuses = {c.get("review_status") or "Pending" for c in claims}
    review_statuses = sorted(base_statuses | dynamic_statuses)
    return {
        "departments": departments,
        "categories": categories,
        "months": months,
        "payment_modes": payment_modes,
        "review_statuses": review_statuses,
    }


def apply_explorer_query(
    claims: List[Dict[str, Any]],
    search: str = "",
    departments: Optional[List[str]] = None,
    categories: Optional[List[str]] = None,
    months: Optional[List[str]] = None,
    payment_modes: Optional[List[str]] = None,
    flag_filter: str = "All",
    review_statuses: Optional[List[str]] = None,
    sort_by: str = "claim_date",
    descending: bool = True,
) -> List[Dict[str, Any]]:
    """Run filtering and sorting for the Claims Explorer view."""
    filtered = filter_claims(
        claims,
        search=search,
        departments=departments,
        categories=categories,
        months=months,
        payment_modes=payment_modes,
        flag_filter=flag_filter,
        review_statuses=review_statuses,
    )
    return sort_claims(filtered, sort_by=sort_by, descending=descending)


def claims_to_csv_bytes(claims: List[Dict[str, Any]]) -> bytes:
    """Serialize filtered claims (including flag reasons) to UTF-8 CSV bytes."""
    buffer = io.StringIO()
    fieldnames = [
        "claim_id",
        "claim_date",
        "employee_id",
        "employee_name",
        "department",
        "category",
        "merchant",
        "description",
        "amount_inr",
        "payment_mode",
        "is_flagged",
        "is_duplicate",
        "flag_reasons",
        "review_status",
        "review_comment",
    ]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    for claim in claims:
        flag_reasons = " | ".join(f.get("reason", "") for f in (claim.get("flags") or []))
        writer.writerow(
            {
                "claim_id": claim.get("claim_id", ""),
                "claim_date": claim.get("claim_date", ""),
                "employee_id": claim.get("employee_id", ""),
                "employee_name": claim.get("employee_name", ""),
                "department": claim.get("department", ""),
                "category": claim.get("category") or "(Uncategorised)",
                "merchant": claim.get("merchant", ""),
                "description": claim.get("description", ""),
                "amount_inr": claim.get("amount_inr", 0),
                "payment_mode": claim.get("payment_mode", ""),
                "is_flagged": claim.get("is_flagged", False),
                "is_duplicate": claim.get("is_duplicate", False),
                "flag_reasons": flag_reasons,
                "review_status": claim.get("review_status", "Pending"),
                "review_comment": claim.get("review_comment", ""),
            }
        )
    return buffer.getvalue().encode("utf-8")
