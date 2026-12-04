"""Frontend data loading, formatting, and table helpers for Screen 3: Claims Explorer."""

from __future__ import annotations

import csv
import html
import io
import json
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.services.claim_query_service import (  # noqa: E402
    enrich_claims_with_flags,
    filter_claims,
    load_claims_from_csv,
    load_policy_limits,
    sort_claims,
)

DEFAULT_CLAIMS_CSV = REPO_ROOT / "P1_SpendSense_Data" / "expense_claims.csv"
DEFAULT_POLICY_CSV = REPO_ROOT / "P1_SpendSense_Data" / "expense_policy.csv"
DEFAULT_SQLITE_PATH = REPO_ROOT / "spendsense.db"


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


def _normalize_api_claim(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a claim payload returned from backend API or SQLite."""
    flags = raw.get("flags") or []
    if isinstance(flags, str):
        try:
            flags = json.loads(flags)
        except ValueError:
            flags = []

    duplicate_of = raw.get("duplicate_of") or []
    if isinstance(duplicate_of, str):
        try:
            duplicate_of = json.loads(duplicate_of)
        except ValueError:
            duplicate_of = [x.strip() for x in duplicate_of.split(",") if x.strip()]

    return {
        "claim_id": str(raw.get("claim_id") or "").strip(),
        "employee_id": str(raw.get("employee_id") or "").strip(),
        "employee_name": str(raw.get("employee_name") or "").strip(),
        "department": str(raw.get("department") or "").strip(),
        "claim_date": str(raw.get("claim_date") or "").strip(),
        "category": str(raw.get("category") or "").strip(),
        "suggested_category": raw.get("suggested_category"),
        "ai_categorised": bool(raw.get("ai_categorised", False)),
        "merchant": str(raw.get("merchant") or "").strip(),
        "description": str(raw.get("description") or "").strip(),
        "amount_inr": int(float(raw.get("amount_inr") or 0)),
        "payment_mode": str(raw.get("payment_mode") or "").strip(),
        "flags": flags if isinstance(flags, list) else [],
        "is_flagged": bool(raw.get("is_flagged", bool(flags))),
        "is_duplicate": bool(raw.get("is_duplicate", False)),
        "duplicate_of": duplicate_of if isinstance(duplicate_of, list) else [],
        "review_status": str(raw.get("review_status") or "Pending").strip() or "Pending",
        "review_comment": str(raw.get("review_comment") or "").strip(),
    }


def _try_load_from_api(api_base_url: str) -> Optional[List[Dict[str, Any]]]:
    """Attempt to fetch claims from the FastAPI backend."""
    base = api_base_url.rstrip("/")
    for endpoint in (f"{base}/claims", f"{base}/api/claims"):
        try:
            resp = requests.get(endpoint, timeout=1.5)
            if resp.status_code != 200:
                continue
            payload = resp.json()
            items = payload.get("claims") if isinstance(payload, dict) else payload
            if isinstance(items, list) and items:
                normalized = [_normalize_api_claim(item) for item in items]
                # Ensure policy/duplicate flags are always populated even if upstream omits them
                if any("flags" not in item for item in items):
                    limits, high_limit = load_policy_limits(DEFAULT_POLICY_CSV)
                    return enrich_claims_with_flags(normalized, limits=limits, high_value_limit=high_limit)
                return normalized
        except (requests.RequestException, ValueError, TypeError):
            continue
    return None


def _try_load_from_sqlite(db_path: Path) -> Optional[List[Dict[str, Any]]]:
    """Attempt to read claims from local SQLite database if a claims table exists."""
    if not db_path.exists():
        return None
    try:
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='claims'")
        if cursor.fetchone() is None:
            conn.close()
            return None
        rows = cursor.execute("SELECT * FROM claims").fetchall()
        conn.close()
        if not rows:
            return None
        normalized = [_normalize_api_claim(dict(row)) for row in rows]
        limits, high_limit = load_policy_limits(DEFAULT_POLICY_CSV)
        return enrich_claims_with_flags(normalized, limits=limits, high_value_limit=high_limit)
    except sqlite3.Error:
        return None


def load_claims_data(api_base_url: Optional[str] = None) -> Tuple[List[Dict[str, Any]], str]:
    """Load claims from Backend API -> Local SQLite -> CSV Data Pack fallback."""
    resolved_api = api_base_url or os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
    api_claims = _try_load_from_api(resolved_api)
    if api_claims is not None:
        return api_claims, f"Live Backend API ({resolved_api})"

    sqlite_claims = _try_load_from_sqlite(DEFAULT_SQLITE_PATH)
    if sqlite_claims is not None:
        return sqlite_claims, f"Local SQLite ({DEFAULT_SQLITE_PATH.name})"

    csv_claims = load_claims_from_csv(DEFAULT_CLAIMS_CSV, DEFAULT_POLICY_CSV)
    return csv_claims, f"CSV Data Pack ({DEFAULT_CLAIMS_CSV.name})"


def get_filter_options(claims: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    """Extract sorted unique values for filter dropdowns."""
    departments = sorted({c["department"] for c in claims if c.get("department")})
    categories = sorted({(c.get("category") or "").strip() or "(Uncategorised)" for c in claims})
    months = sorted({str(c.get("claim_date", ""))[:7] for c in claims if len(str(c.get("claim_date", ""))) >= 7})
    payment_modes = sorted({c["payment_mode"] for c in claims if c.get("payment_mode")})
    review_statuses = sorted({c.get("review_status") or "Pending" for c in claims})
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
