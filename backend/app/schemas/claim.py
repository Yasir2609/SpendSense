"""Pydantic schemas for expense claims, policy rules, and upload overview."""

from typing import Any
from pydantic import BaseModel, ConfigDict, Field

from app.core.constants import REVIEW_STATUS_PENDING


class ClaimItem(BaseModel):
    """Serialized representation of a single expense claim."""

    model_config = ConfigDict(from_attributes=True)

    claim_id: str
    employee_id: str
    employee_name: str
    department: str
    claim_date: str
    category: str | None = None
    merchant: str
    description: str = ""
    amount_inr: int
    payment_mode: str
    extra_data: dict[str, Any] = Field(default_factory=dict)
    ai_suggested_category: str | None = None
    is_duplicate: bool = False
    duplicate_of: str | None = None
    policy_flags: list[dict[str, Any]] = Field(default_factory=list)
    review_status: str = REVIEW_STATUS_PENDING
    reviewer_comment: str = ""


class PolicyRuleItem(BaseModel):
    """Serialized representation of a single expense policy rule."""

    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    category: str
    rule: str
    limit_inr: int | None = None
    extra_data: dict[str, Any] = Field(default_factory=dict)


class OverviewSummary(BaseModel):
    """Overview metrics and preview rows returned after upload or reload."""

    total_claims: int
    total_amount_inr: int
    start_date: str | None = None
    end_date: str | None = None
    missing_category_count: int
    duplicate_count: int
    policy_rule_count: int
    claims_columns: list[str] = Field(default_factory=list)
    policy_columns: list[str] = Field(default_factory=list)
    preview_claims: list[ClaimItem] = Field(default_factory=list)
    policy_rules: list[PolicyRuleItem] = Field(default_factory=list)


class ClaimCategoryUpdateRequest(BaseModel):
    """Request payload when a reviewer accepts or edits a claim category."""

    category: str = Field(..., min_length=1, max_length=100)
