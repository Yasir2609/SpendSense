"""Policy rule evaluation service using Pandas for Member 4: Policy Review."""

import re
import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from backend.app.schemas.review import ClaimRecord, PolicyFlag, PolicyRule
from backend.app.services.duplicate_service import (
    build_duplicate_flag,
    find_duplicate_groups,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_POLICY_PATH = REPO_ROOT / "P1_SpendSense_Data" / "expense_policy.csv"
DEFAULT_CLAIMS_PATH = REPO_ROOT / "P1_SpendSense_Data" / "expense_claims.csv"

DEFAULT_MEALS_LIMIT = 1500
DEFAULT_LOCAL_TRAVEL_LIMIT = 3000
DEFAULT_HOTEL_LIMIT_PER_NIGHT = 6000
DEFAULT_FINANCE_REVIEW_LIMIT = 25000


@dataclass(frozen=True)
class PolicyLimits:
    """Numeric policy thresholds loaded from expense_policy.csv."""

    meals_limit: int = DEFAULT_MEALS_LIMIT
    local_travel_limit: int = DEFAULT_LOCAL_TRAVEL_LIMIT
    hotel_limit_per_night: int = DEFAULT_HOTEL_LIMIT_PER_NIGHT
    finance_review_limit: int = DEFAULT_FINANCE_REVIEW_LIMIT


def load_policy_rules(
    policy_csv_path: Optional[Path] = None,
) -> Tuple[List[PolicyRule], PolicyLimits]:
    """Load policy rules and numeric thresholds from expense_policy.csv using Pandas."""
    rules: List[PolicyRule] = []
    limits_kwargs: Dict[str, int] = {}

    if policy_csv_path is None:
        # Policy rows are active only after upload. Never preload the bundled sample.
        database_url = os.getenv("DATABASE_URL", "sqlite:///./spendsense.db")
        if database_url.startswith("sqlite:///"):
            db_path = Path(database_url.removeprefix("sqlite:///"))
            if not db_path.is_absolute():
                db_path = (REPO_ROOT / db_path).resolve()
            if db_path.exists():
                try:
                    with sqlite3.connect(str(db_path)) as conn:
                        exists = conn.execute(
                            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='policy_rules'"
                        ).fetchone()
                        if exists:
                            rows = conn.execute(
                                "SELECT category, rule, limit_inr FROM policy_rules ORDER BY id"
                            ).fetchall()
                            for category, rule_text, raw_limit in rows:
                                limit_val = int(raw_limit) if raw_limit is not None else None
                                rules.append(
                                    PolicyRule(
                                        category=category,
                                        rule=rule_text,
                                        limit_inr=limit_val,
                                    )
                                )
                                if limit_val is not None:
                                    limit_fields = {
                                        "Meals": "meals_limit",
                                        "Travel - Local": "local_travel_limit",
                                        "Hotel": "hotel_limit_per_night",
                                        "Any": "finance_review_limit",
                                    }
                                    field_name = limit_fields.get(category)
                                    if field_name:
                                        limits_kwargs[field_name] = limit_val
                except sqlite3.Error:
                    pass
        return rules, PolicyLimits(**limits_kwargs)

    path = Path(policy_csv_path)

    if not path.exists():
        return rules, PolicyLimits()

    policy_df = pd.read_csv(path, dtype=str, keep_default_na=False)
    for row in policy_df.to_dict(orient="records"):
        category = str(row.get("category", "")).strip()
        rule_text = str(row.get("rule", "")).strip()
        raw_limit = str(row.get("limit_inr", "")).strip()
        limit_val = int(raw_limit) if raw_limit.isdigit() else None

        rules.append(PolicyRule(category=category, rule=rule_text, limit_inr=limit_val))

        if limit_val is None:
            continue
        if category == "Meals":
            limits_kwargs["meals_limit"] = limit_val
        elif category == "Travel - Local":
            limits_kwargs["local_travel_limit"] = limit_val
        elif category == "Hotel":
            limits_kwargs["hotel_limit_per_night"] = limit_val
        elif category == "Any":
            limits_kwargs["finance_review_limit"] = limit_val

    return rules, PolicyLimits(**limits_kwargs)


def load_claims_from_csv(claims_csv_path: Optional[Path] = None) -> List[ClaimRecord]:
    """Read ClaimRecord rows from expense_claims.csv using Pandas."""
    path = Path(claims_csv_path) if claims_csv_path else DEFAULT_CLAIMS_PATH
    if not path.exists():
        return []

    claims_df = pd.read_csv(path, dtype=str, keep_default_na=False)
    claims: List[ClaimRecord] = []
    for row in claims_df.to_dict(orient="records"):
        claims.append(
            ClaimRecord(
                claim_id=str(row["claim_id"]).strip(),
                employee_id=str(row["employee_id"]).strip(),
                employee_name=str(row["employee_name"]).strip(),
                department=str(row["department"]).strip(),
                claim_date=str(row["claim_date"]).strip(),
                category=str(row.get("category", "")).strip(),
                merchant=str(row["merchant"]).strip(),
                description=str(row.get("description", "")).strip(),
                amount_inr=int(float(row["amount_inr"])),
                payment_mode=str(row.get("payment_mode", "")).strip(),
            )
        )
    return claims


def _extract_nights(description: str) -> int:
    """Parse number of hotel nights from description; defaults to 1."""
    match = re.search(r"(\d+)\s*night", description, flags=re.IGNORECASE)
    if not match:
        return 1
    nights = int(match.group(1))
    return nights if nights >= 1 else 1


def evaluate_single_claim(
    claim: ClaimRecord,
    limits: PolicyLimits,
    duplicate_of: Optional[List[str]] = None,
    effective_category: Optional[str] = None,
) -> List[PolicyFlag]:
    """Evaluate all policy limits, Finance review threshold, and duplicate flags for one claim."""
    flags: List[PolicyFlag] = []
    category = (effective_category if effective_category is not None else claim.category).strip()

    if category == "Meals" and claim.amount_inr > limits.meals_limit:
        flags.append(
            PolicyFlag(
                rule_code="MEALS_LIMIT",
                category="Meals",
                reason=(
                    f"Meals claim of ₹{claim.amount_inr:,} exceeds the "
                    f"₹{limits.meals_limit:,} per-claim limit."
                ),
                severity="warning",
            )
        )
    elif category == "Travel - Local" and claim.amount_inr > limits.local_travel_limit:
        flags.append(
            PolicyFlag(
                rule_code="LOCAL_TRAVEL_LIMIT",
                category="Travel - Local",
                reason=(
                    f"Local travel claim of ₹{claim.amount_inr:,} exceeds the "
                    f"₹{limits.local_travel_limit:,} per-claim limit."
                ),
                severity="warning",
            )
        )
    elif category == "Hotel":
        nights = _extract_nights(claim.description)
        per_night = claim.amount_inr / nights
        if per_night > limits.hotel_limit_per_night:
            flags.append(
                PolicyFlag(
                    rule_code="HOTEL_LIMIT",
                    category="Hotel",
                    reason=(
                        f"Hotel stay of ₹{claim.amount_inr:,} across {nights} night(s) "
                        f"(₹{per_night:,.0f}/night) exceeds the "
                        f"₹{limits.hotel_limit_per_night:,}/night limit."
                    ),
                    severity="warning",
                )
            )

    if claim.amount_inr > limits.finance_review_limit:
        flags.append(
            PolicyFlag(
                rule_code="FINANCE_REVIEW",
                category="Any",
                reason=(
                    f"Claim amount ₹{claim.amount_inr:,} exceeds ₹{limits.finance_review_limit:,} "
                    "and requires Finance review."
                ),
                severity="high",
            )
        )

    if duplicate_of:
        flags.append(build_duplicate_flag(claim, duplicate_of))

    return flags


def evaluate_all_claims(
    claims: List[ClaimRecord],
    limits: Optional[PolicyLimits] = None,
    category_overrides: Optional[Dict[str, str]] = None,
) -> Dict[str, List[PolicyFlag]]:
    """Evaluate policy rules and duplicates across all claims; returns claim_id -> flags."""
    active_limits = limits or PolicyLimits()
    duplicates_by_claim = find_duplicate_groups(claims)
    overrides = category_overrides or {}

    results: Dict[str, List[PolicyFlag]] = {}
    for claim in claims:
        effective_cat = overrides.get(claim.claim_id, claim.category)
        results[claim.claim_id] = evaluate_single_claim(
            claim=claim,
            limits=active_limits,
            duplicate_of=duplicates_by_claim.get(claim.claim_id),
            effective_category=effective_cat,
        )
    return results
