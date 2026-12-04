"""Deterministic query, search, filter, sort, and policy-flag evaluation for Claims Explorer."""

from __future__ import annotations

import csv
import json
import os
import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


DEFAULT_POLICY_LIMITS: Dict[str, int] = {
    "Meals": 1500,
    "Travel - Local": 3000,
    "Hotel": 6000,
}
HIGH_VALUE_THRESHOLD_INR = 25000
DUPLICATE_CODES = {"DUPLICATE_CLAIM", "DUPLICATE"}


def _parse_policy_limit_rows(rows: Iterable[Dict[str, Any]]) -> Tuple[Dict[str, int], int]:
    """Extract category limits and high-value threshold from policy rule dicts."""
    limits = dict(DEFAULT_POLICY_LIMITS)
    high_value_limit = HIGH_VALUE_THRESHOLD_INR

    for row in rows:
        category = str(row.get("category") or "").strip()
        rule = str(row.get("rule") or "").strip().lower()
        raw_limit = row.get("limit_inr")
        if raw_limit is None or str(raw_limit).strip() == "":
            continue
        try:
            limit_val = int(float(str(raw_limit).strip()))
        except ValueError:
            continue

        if category == "Any" and "above" in rule:
            high_value_limit = limit_val
        elif category and category != "Any":
            limits[category] = limit_val

    return limits, high_value_limit


def load_policy_limits(policy_csv_path: Path) -> Tuple[Dict[str, int], int]:
    """Load category limits and high-value threshold from expense_policy.csv."""
    if not policy_csv_path.exists():
        return dict(DEFAULT_POLICY_LIMITS), HIGH_VALUE_THRESHOLD_INR

    with policy_csv_path.open("r", encoding="utf-8", newline="") as handle:
        return _parse_policy_limit_rows(csv.DictReader(handle))


def _normalize_flag(flag: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize flag dicts across Claims Explorer ('code') and Policy Review ('rule_code')."""
    code = str(flag.get("code") or flag.get("rule_code") or "FLAG").strip()
    related = flag.get("related_claim_ids") or []
    return {
        "code": code,
        "rule_code": str(flag.get("rule_code") or code),
        "reason": str(flag.get("reason") or "").strip(),
        "severity": str(flag.get("severity") or "medium").strip().lower(),
        "related_claim_ids": list(related) if isinstance(related, list) else [],
    }


def normalize_claim_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a claim dict across CSV, Yasir's SQLite schema, and API payloads."""
    raw_flags = raw.get("flags") if raw.get("flags") is not None else raw.get("policy_flags")
    if isinstance(raw_flags, str):
        try:
            raw_flags = json.loads(raw_flags)
        except ValueError:
            raw_flags = []
    flags = (
        [_normalize_flag(f) for f in raw_flags if isinstance(f, dict)]
        if isinstance(raw_flags, list)
        else []
    )

    raw_dup = raw.get("duplicate_of")
    if isinstance(raw_dup, list):
        duplicate_of = [str(x).strip() for x in raw_dup if str(x).strip()]
    elif isinstance(raw_dup, str) and raw_dup.strip():
        try:
            parsed = json.loads(raw_dup)
            if isinstance(parsed, list):
                duplicate_of = [str(x).strip() for x in parsed if str(x).strip()]
            else:
                duplicate_of = [x.strip() for x in raw_dup.split(",") if x.strip()]
        except ValueError:
            duplicate_of = [x.strip() for x in raw_dup.split(",") if x.strip()]
    else:
        duplicate_of = []

    category = str(raw.get("category") or "").strip()
    suggested = raw.get("suggested_category") or raw.get("ai_suggested_category")
    suggested_str = str(suggested).strip() if suggested else None
    comment = raw.get("review_comment")
    if comment is None:
        comment = raw.get("reviewer_comment") or ""

    return {
        "claim_id": str(raw.get("claim_id") or "").strip(),
        "employee_id": str(raw.get("employee_id") or "").strip(),
        "employee_name": str(raw.get("employee_name") or "").strip(),
        "department": str(raw.get("department") or "").strip(),
        "claim_date": str(raw.get("claim_date") or "").strip(),
        "category": category,
        "suggested_category": suggested_str,
        "ai_categorised": bool(raw.get("ai_categorised", bool(suggested_str and category))),
        "merchant": str(raw.get("merchant") or "").strip(),
        "description": str(raw.get("description") or "").strip(),
        "amount_inr": int(float(raw.get("amount_inr") or 0)),
        "payment_mode": str(raw.get("payment_mode") or "").strip(),
        "flags": flags,
        "is_flagged": bool(raw.get("is_flagged", bool(flags))),
        "is_duplicate": bool(raw.get("is_duplicate", False)),
        "duplicate_of": duplicate_of,
        "review_status": str(raw.get("review_status") or "Pending").strip() or "Pending",
        "review_comment": str(comment).strip(),
    }


def load_claims_from_csv(
    claims_csv_path: Path,
    policy_csv_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Load claims from CSV and enrich them with deterministic policy and duplicate flags."""
    if not claims_csv_path.exists():
        return []

    rows: List[Dict[str, Any]] = []
    with claims_csv_path.open("r", encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(handle):
            rows.append(normalize_claim_record(raw))

    limits, high_value_limit = (
        load_policy_limits(policy_csv_path)
        if policy_csv_path is not None
        else (dict(DEFAULT_POLICY_LIMITS), HIGH_VALUE_THRESHOLD_INR)
    )
    return enrich_claims_with_flags(rows, limits=limits, high_value_limit=high_value_limit)


def resolve_sqlite_path(repo_root: Path, database_url: Optional[str] = None) -> Path:
    """Resolve DATABASE_URL (e.g. sqlite:///./spendsense.db) to a local Path."""
    try:
        from dotenv import load_dotenv

        load_dotenv(repo_root / ".env")
    except ImportError:
        pass

    raw_url = (database_url or os.getenv("DATABASE_URL") or "sqlite:///./spendsense.db").strip()
    if raw_url.startswith("sqlite:///"):
        raw_path = raw_url[len("sqlite:///") :]
        db_path = Path(raw_path)
        if not db_path.is_absolute():
            root_candidate = (repo_root / db_path).resolve()
            backend_candidate = (repo_root / "backend" / db_path).resolve()
            if root_candidate.exists() or not backend_candidate.exists():
                return root_candidate
            return backend_candidate
        return db_path
    return (repo_root / "spendsense.db").resolve()


def overlay_policy_reviews(claims: List[Dict[str, Any]], db_path: Path) -> List[Dict[str, Any]]:
    """Overlay Member 4's policy_reviews decisions and comments from SQLite onto claims."""
    if not db_path.exists():
        return claims

    try:
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        exists = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='policy_reviews'"
        ).fetchone()
        if exists is None:
            conn.close()
            return claims
        rows = conn.execute("SELECT claim_id, status, comment FROM policy_reviews").fetchall()
        conn.close()
    except sqlite3.Error:
        return claims

    reviews_by_id = {
        str(row["claim_id"]).strip(): {
            "status": str(row["status"] or "Pending").strip() or "Pending",
            "comment": str(row["comment"] or "").strip(),
        }
        for row in rows
    }
    if not reviews_by_id:
        return claims

    updated: List[Dict[str, Any]] = []
    for claim in claims:
        item = dict(claim)
        review = reviews_by_id.get(item["claim_id"])
        if review is not None:
            item["review_status"] = review["status"]
            item["review_comment"] = review["comment"]
        updated.append(item)
    return updated


def load_claims_from_sqlite_or_csv(
    db_path: Path,
    claims_csv_path: Path,
    policy_csv_path: Optional[Path] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    """Load claims from Yasir's SQLite tables when populated, otherwise CSV, and overlay Member 4 reviews."""
    limits, high_value_limit = (
        load_policy_limits(policy_csv_path)
        if policy_csv_path is not None
        else (dict(DEFAULT_POLICY_LIMITS), HIGH_VALUE_THRESHOLD_INR)
    )

    claims: Optional[List[Dict[str, Any]]] = None
    source_label = f"CSV Data Pack ({claims_csv_path.name})"

    if db_path.exists():
        try:
            conn = sqlite3.connect(str(db_path))
            conn.row_factory = sqlite3.Row

            policy_exists = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='policy_rules'"
            ).fetchone()
            if policy_exists is not None:
                rule_rows = conn.execute("SELECT category, rule, limit_inr FROM policy_rules").fetchall()
                if rule_rows:
                    limits, high_value_limit = _parse_policy_limit_rows([dict(r) for r in rule_rows])

            claims_exists = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='claims'"
            ).fetchone()
            if claims_exists is not None:
                db_rows = conn.execute("SELECT * FROM claims").fetchall()
                if db_rows:
                    normalized = [normalize_claim_record(dict(r)) for r in db_rows]
                    claims = enrich_claims_with_flags(
                        normalized, limits=limits, high_value_limit=high_value_limit
                    )
                    source_label = f"Local SQLite ({db_path.name})"
            conn.close()
        except sqlite3.Error:
            claims = None

    if claims is None:
        claims = load_claims_from_csv(claims_csv_path, policy_csv_path)

    claims = overlay_policy_reviews(claims, db_path)
    return claims, source_label


def _extract_nights(description: str) -> int:
    """Parse number of hotel nights from description (matches Member 4 policy_service)."""
    match = re.search(r"(\d+)\s*night", str(description or ""), flags=re.IGNORECASE)
    if not match:
        return 1
    nights = int(match.group(1))
    return nights if nights >= 1 else 1


def enrich_claims_with_flags(
    claims: Iterable[Dict[str, Any]],
    limits: Optional[Dict[str, int]] = None,
    high_value_limit: int = HIGH_VALUE_THRESHOLD_INR,
) -> List[Dict[str, Any]]:
    """Evaluate all policy limits and duplicate rules on a list of claim dicts."""
    active_limits = limits or DEFAULT_POLICY_LIMITS
    claim_list = [dict(c) for c in claims]

    # Duplicate key per expense_policy.csv: employee_id + claim_date + merchant + amount_inr
    duplicate_groups: Dict[Tuple[str, str, str, int], List[str]] = defaultdict(list)
    for claim in claim_list:
        key = (
            str(claim.get("employee_id", "")).strip(),
            str(claim.get("claim_date", "")).strip(),
            str(claim.get("merchant", "")).strip().lower(),
            int(claim.get("amount_inr", 0)),
        )
        duplicate_groups[key].append(str(claim.get("claim_id", "")).strip())

    enriched: List[Dict[str, Any]] = []
    for claim in claim_list:
        flags: List[Dict[str, Any]] = []
        category = str(claim.get("category") or "").strip()
        amount = int(claim.get("amount_inr") or 0)
        claim_id = str(claim.get("claim_id") or "").strip()

        if category == "Hotel" and category in active_limits:
            limit_val = active_limits[category]
            nights = _extract_nights(str(claim.get("description") or ""))
            per_night = amount / nights
            if per_night > limit_val:
                flags.append(
                    {
                        "code": "CATEGORY_LIMIT_EXCEEDED",
                        "reason": (
                            f"Hotel stay ₹{amount:,} across {nights} night(s) "
                            f"(₹{per_night:,.0f}/night) exceeds policy limit of ₹{limit_val:,}/night"
                        ),
                        "severity": "medium",
                        "related_claim_ids": [],
                    }
                )
        elif category in active_limits and amount > active_limits[category]:
            limit_val = active_limits[category]
            flags.append(
                {
                    "code": "CATEGORY_LIMIT_EXCEEDED",
                    "reason": f"{category} amount ₹{amount:,} exceeds policy limit of ₹{limit_val:,}",
                    "severity": "medium",
                    "related_claim_ids": [],
                }
            )

        if amount > high_value_limit:
            flags.append(
                {
                    "code": "HIGH_VALUE_FINANCE_REVIEW",
                    "reason": f"Amount ₹{amount:,} exceeds ₹{high_value_limit:,} and requires Finance review",
                    "severity": "high",
                    "related_claim_ids": [],
                }
            )

        dup_key = (
            str(claim.get("employee_id", "")).strip(),
            str(claim.get("claim_date", "")).strip(),
            str(claim.get("merchant", "")).strip().lower(),
            amount,
        )
        matching_ids = [cid for cid in duplicate_groups[dup_key] if cid and cid != claim_id]
        is_duplicate = len(matching_ids) > 0
        if is_duplicate:
            flags.append(
                {
                    "code": "DUPLICATE_CLAIM",
                    "reason": (
                        "Duplicate of claim(s) "
                        + ", ".join(matching_ids)
                        + " (same employee, date, merchant, and amount)"
                    ),
                    "severity": "high",
                    "related_claim_ids": matching_ids,
                }
            )

        existing_flags = claim.get("flags")
        if isinstance(existing_flags, list) and existing_flags:
            seen = {(f.get("code"), f.get("reason")) for f in flags}
            for ef in existing_flags:
                if isinstance(ef, dict):
                    norm_ef = _normalize_flag(ef)
                    pair = (norm_ef.get("code"), norm_ef.get("reason"))
                    if pair not in seen:
                        flags.append(norm_ef)
                        seen.add(pair)

        claim["flags"] = flags
        claim["is_flagged"] = len(flags) > 0
        claim["is_duplicate"] = is_duplicate or any(
            (f.get("code") or f.get("rule_code")) in DUPLICATE_CODES for f in flags
        )
        claim["duplicate_of"] = matching_ids or list(claim.get("duplicate_of") or [])
        claim["review_status"] = claim.get("review_status") or "Pending"
        claim["review_comment"] = claim.get("review_comment") or ""
        enriched.append(claim)

    return enriched


def filter_claims(
    claims: Iterable[Dict[str, Any]],
    search: Optional[str] = None,
    departments: Optional[List[str]] = None,
    categories: Optional[List[str]] = None,
    months: Optional[List[str]] = None,
    payment_modes: Optional[List[str]] = None,
    flag_filter: str = "All",
    review_statuses: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Filter claims by search query, facets, flag status, and review status."""
    query = (search or "").strip().lower()
    dept_set = {d.strip() for d in departments} if departments else None
    cat_set = {c.strip() for c in categories} if categories else None
    month_set = {m.strip() for m in months} if months else None
    mode_set = {p.strip() for p in payment_modes} if payment_modes else None
    status_set = {s.strip() for s in review_statuses} if review_statuses else None

    results: List[Dict[str, Any]] = []
    for claim in claims:
        if query:
            searchable = " ".join(
                [
                    str(claim.get("claim_id", "")),
                    str(claim.get("employee_id", "")),
                    str(claim.get("employee_name", "")),
                    str(claim.get("merchant", "")),
                    str(claim.get("description", "")),
                    str(claim.get("category", "")),
                    str(claim.get("department", "")),
                ]
            ).lower()
            if query not in searchable:
                continue

        if dept_set and claim.get("department") not in dept_set:
            continue

        claim_cat = (claim.get("category") or "").strip() or "(Uncategorised)"
        if cat_set and claim_cat not in cat_set:
            continue

        claim_month = str(claim.get("claim_date", ""))[:7]
        if month_set and claim_month not in month_set:
            continue

        if mode_set and claim.get("payment_mode") not in mode_set:
            continue

        if status_set and (claim.get("review_status") or "Pending") not in status_set:
            continue

        flags = claim.get("flags") or []
        is_flagged = len(flags) > 0
        is_dup = bool(claim.get("is_duplicate"))
        has_policy_breach = any((f.get("code") or f.get("rule_code")) not in DUPLICATE_CODES for f in flags)

        if flag_filter == "Flagged Only" and not is_flagged:
            continue
        if flag_filter == "Clean Only" and is_flagged:
            continue
        if flag_filter == "Duplicates Only" and not is_dup:
            continue
        if flag_filter == "Policy Limit Breaches Only" and not has_policy_breach:
            continue

        results.append(claim)

    return results


def sort_claims(
    claims: Iterable[Dict[str, Any]],
    sort_by: str = "claim_date",
    descending: bool = True,
) -> List[Dict[str, Any]]:
    """Sort claims safely by a chosen field."""
    valid_keys = {
        "claim_date",
        "amount_inr",
        "employee_name",
        "department",
        "category",
        "merchant",
        "claim_id",
        "review_status",
        "flag_count",
    }
    key_name = sort_by if sort_by in valid_keys else "claim_date"

    def _sort_key(item: Dict[str, Any]) -> Any:
        if key_name == "amount_inr":
            return int(item.get("amount_inr") or 0)
        if key_name == "flag_count":
            return len(item.get("flags") or [])
        return str(item.get(key_name) or "").lower()

    return sorted(claims, key=_sort_key, reverse=descending)
