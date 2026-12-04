"""Duplicate claim detection service for Member 4: Policy Review.

Rule from expense_policy.csv:
Duplicate = same employee_id + claim_date + merchant + amount_inr (different claim_id).
"""

from collections import defaultdict
from typing import Dict, Iterable, List, Tuple

from backend.app.schemas.review import ClaimRecord, PolicyFlag


def duplicate_key(claim: ClaimRecord) -> Tuple[str, str, str, int]:
    """Return the strict 4-field duplicate key: (employee_id, claim_date, merchant, amount_inr)."""
    return (
        claim.employee_id.strip().upper(),
        claim.claim_date.strip(),
        claim.merchant.strip().lower(),
        int(claim.amount_inr),
    )


def find_duplicate_groups(claims: Iterable[ClaimRecord]) -> Dict[str, List[str]]:
    """Map each duplicate claim_id to the list of other matching claim_ids."""
    groups: Dict[Tuple[str, str, str, int], List[str]] = defaultdict(list)
    for claim in claims:
        key = duplicate_key(claim)
        if claim.claim_id not in groups[key]:
            groups[key].append(claim.claim_id)

    duplicates_by_claim: Dict[str, List[str]] = {}
    for claim_ids in groups.values():
        if len(claim_ids) > 1:
            for cid in claim_ids:
                duplicates_by_claim[cid] = [other for other in claim_ids if other != cid]
    return duplicates_by_claim


def build_duplicate_flag(claim: ClaimRecord, duplicate_of: List[str]) -> PolicyFlag:
    """Create a clear human-readable DUPLICATE flag for a claim."""
    other_ids = ", ".join(duplicate_of)
    return PolicyFlag(
        rule_code="DUPLICATE",
        category="Any",
        reason=(
            f"Duplicate of {other_ids} (same employee {claim.employee_id}, "
            f"date {claim.claim_date}, merchant {claim.merchant}, "
            f"amount ₹{claim.amount_inr:,})."
        ),
        severity="high",
    )
