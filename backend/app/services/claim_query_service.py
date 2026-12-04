"""Deterministic query, search, filter, sort, and policy-flag evaluation for Claims Explorer."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


DEFAULT_POLICY_LIMITS: Dict[str, int] = {
    "Meals": 1500,
    "Travel - Local": 3000,
    "Hotel": 6000,
}
HIGH_VALUE_THRESHOLD_INR = 25000


def load_policy_limits(policy_csv_path: Path) -> Tuple[Dict[str, int], int]:
    """Load category limits and high-value threshold from expense_policy.csv."""
    limits = dict(DEFAULT_POLICY_LIMITS)
    high_value_limit = HIGH_VALUE_THRESHOLD_INR

    if not policy_csv_path.exists():
        return limits, high_value_limit

    with policy_csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            category = (row.get("category") or "").strip()
            rule = (row.get("rule") or "").strip().lower()
            raw_limit = (row.get("limit_inr") or "").strip()
            if not raw_limit:
                continue
            try:
                limit_val = int(float(raw_limit))
            except ValueError:
                continue

            if category == "Any" and "above" in rule:
                high_value_limit = limit_val
            elif category and category != "Any":
                limits[category] = limit_val

    return limits, high_value_limit


def load_claims_from_csv(
    claims_csv_path: Path,
    policy_csv_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Load claims from CSV and enrich them with deterministic policy and duplicate flags."""
    if not claims_csv_path.exists():
        return []

    rows: List[Dict[str, Any]] = []
    with claims_csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            amount_raw = (raw.get("amount_inr") or "0").strip()
            try:
                amount_inr = int(float(amount_raw))
            except ValueError:
                amount_inr = 0

            rows.append(
                {
                    "claim_id": (raw.get("claim_id") or "").strip(),
                    "employee_id": (raw.get("employee_id") or "").strip(),
                    "employee_name": (raw.get("employee_name") or "").strip(),
                    "department": (raw.get("department") or "").strip(),
                    "claim_date": (raw.get("claim_date") or "").strip(),
                    "category": (raw.get("category") or "").strip(),
                    "suggested_category": None,
                    "ai_categorised": False,
                    "merchant": (raw.get("merchant") or "").strip(),
                    "description": (raw.get("description") or "").strip(),
                    "amount_inr": amount_inr,
                    "payment_mode": (raw.get("payment_mode") or "").strip(),
                    "review_status": "Pending",
                    "review_comment": "",
                }
            )

    limits, high_value_limit = (
        load_policy_limits(policy_csv_path)
        if policy_csv_path is not None
        else (dict(DEFAULT_POLICY_LIMITS), HIGH_VALUE_THRESHOLD_INR)
    )
    return enrich_claims_with_flags(rows, limits=limits, high_value_limit=high_value_limit)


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

        if category in active_limits and amount > active_limits[category]:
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

        # Preserve any pre-computed flags if upstream policy_service attached extra ones without duplicating codes
        existing_flags = claim.get("flags")
        if isinstance(existing_flags, list) and existing_flags:
            seen = {(f.get("code"), f.get("reason")) for f in flags}
            for ef in existing_flags:
                if isinstance(ef, dict):
                    pair = (ef.get("code"), ef.get("reason"))
                    if pair not in seen:
                        flags.append(ef)
                        seen.add(pair)

        claim["flags"] = flags
        claim["is_flagged"] = len(flags) > 0
        claim["is_duplicate"] = is_duplicate or any(
            f.get("code") == "DUPLICATE_CLAIM" for f in flags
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
        has_policy_breach = any(f.get("code") != "DUPLICATE_CLAIM" for f in flags)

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
