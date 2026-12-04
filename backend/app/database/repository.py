"""Database repository layer for expense claims and policy rules."""

import json
from typing import Any
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.claim import Claim, PolicyRule
from app.schemas.claim import ClaimItem, PolicyRuleItem
from app.utils.helpers import parse_flags_json


def _parse_extra_data(raw_extra: str | None) -> dict[str, Any]:
    """Safely parse stored extra CSV columns JSON text into a dictionary."""
    if not raw_extra:
        return {}
    try:
        parsed = json.loads(raw_extra)
        return parsed if isinstance(parsed, dict) else {}
    except (ValueError, TypeError):
        return {}


def claim_to_schema(claim: Claim) -> ClaimItem:
    """Convert a Claim ORM instance into a ClaimItem Pydantic schema."""
    return ClaimItem(
        claim_id=claim.claim_id,
        employee_id=claim.employee_id,
        employee_name=claim.employee_name,
        department=claim.department,
        claim_date=claim.claim_date,
        category=claim.category,
        merchant=claim.merchant,
        description=claim.description or "",
        amount_inr=claim.amount_inr,
        payment_mode=claim.payment_mode,
        extra_data=_parse_extra_data(claim.extra_data),
        ai_suggested_category=claim.ai_suggested_category,
        is_duplicate=bool(claim.is_duplicate),
        duplicate_of=claim.duplicate_of,
        policy_flags=parse_flags_json(claim.policy_flags),
        review_status=claim.review_status,
        reviewer_comment=claim.reviewer_comment or "",
    )


def policy_rule_to_schema(policy_rule: PolicyRule) -> PolicyRuleItem:
    """Convert a PolicyRule ORM instance into a PolicyRuleItem Pydantic schema."""
    return PolicyRuleItem(
        id=policy_rule.id,
        category=policy_rule.category,
        rule=policy_rule.rule,
        limit_inr=policy_rule.limit_inr,
        extra_data=_parse_extra_data(policy_rule.extra_data),
    )


def get_all_claims(db: Session) -> list[Claim]:
    """Return all expense claims ordered by date and claim ID."""
    return (
        db.query(Claim)
        .order_by(Claim.claim_date.asc(), Claim.claim_id.asc())
        .all()
    )


def get_claim_by_id(db: Session, claim_id: str) -> Claim | None:
    """Fetch a single expense claim by its primary claim_id."""
    return db.query(Claim).filter(Claim.claim_id == claim_id).first()


def get_all_policy_rules(db: Session) -> list[PolicyRule]:
    """Return all persisted policy rules ordered by insertion ID."""
    return db.query(PolicyRule).order_by(PolicyRule.id.asc()).all()


def get_missing_category_claims(db: Session) -> list[Claim]:
    """Return all claims that have a null, empty, or whitespace-only category."""
    return (
        db.query(Claim)
        .filter(or_(Claim.category.is_(None), func.trim(Claim.category) == ""))
        .order_by(Claim.claim_date.asc(), Claim.claim_id.asc())
        .all()
    )


def replace_claims(db: Session, claim_records: list[dict[str, Any]]) -> int:
    """Atomically overwrite all rows in the claims table without touching policy_rules."""
    try:
        db.query(Claim).delete()
        new_claims = [
            Claim(
                claim_id=record["claim_id"],
                employee_id=record["employee_id"],
                employee_name=record["employee_name"],
                department=record["department"],
                claim_date=record["claim_date"],
                category=record.get("category"),
                merchant=record["merchant"],
                description=record.get("description", ""),
                amount_inr=record["amount_inr"],
                payment_mode=record["payment_mode"],
                extra_data=json.dumps(record.get("extra_data") or {}),
            )
            for record in claim_records
        ]
        db.add_all(new_claims)
        db.commit()
        return len(new_claims)
    except Exception:
        db.rollback()
        raise


def replace_policy_rules(db: Session, policy_records: list[dict[str, Any]]) -> int:
    """Atomically overwrite all rows in policy_rules without touching claims."""
    try:
        db.query(PolicyRule).delete()
        new_rules = [
            PolicyRule(
                category=record["category"],
                rule=record["rule"],
                limit_inr=record.get("limit_inr"),
                extra_data=json.dumps(record.get("extra_data") or {}),
            )
            for record in policy_records
        ]
        db.add_all(new_rules)
        db.commit()
        return len(new_rules)
    except Exception:
        db.rollback()
        raise


def update_claim_category(
    db: Session,
    claim_id: str,
    category: str,
) -> Claim | None:
    """Persist the reviewer's accepted or edited category for a single claim."""
    try:
        claim = get_claim_by_id(db, claim_id)
        if claim is None:
            return None
        claim.category = category
        db.commit()
        db.refresh(claim)
        return claim
    except Exception:
        db.rollback()
        raise
