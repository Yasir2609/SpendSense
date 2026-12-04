"""Pydantic schemas for Member 4: Policy Review (rules, duplicates, approve/reject)."""

from enum import Enum
from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, Field

DataT = TypeVar("DataT")


class ReviewStatus(str, Enum):
    """Allowed review states for an expense claim."""

    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"


class ClaimRecord(BaseModel):
    """Represents a single expense claim row from expense_claims.csv or SQLite."""

    claim_id: str
    employee_id: str
    employee_name: str
    department: str
    claim_date: str
    category: str = ""
    merchant: str
    description: str = ""
    amount_inr: int
    payment_mode: str = ""


class PolicyRule(BaseModel):
    """Represents a single rule loaded from expense_policy.csv."""

    category: str
    rule: str
    limit_inr: Optional[int] = None


class PolicyFlag(BaseModel):
    """A single policy violation or review flag attached to a claim."""

    rule_code: str = Field(
        ...,
        description="Short identifier such as MEALS_LIMIT, HOTEL_LIMIT, FINANCE_REVIEW, DUPLICATE.",
    )
    category: str = Field(..., description="Policy category that triggered the flag.")
    reason: str = Field(..., description="Human-readable explanation shown to the reviewer.")
    severity: str = Field(
        default="warning",
        description="Flag severity: 'warning' (policy limit) or 'high' (finance review / duplicate).",
    )


class ReviewDecision(BaseModel):
    """Persisted reviewer decision and comment for a claim."""

    claim_id: str
    status: ReviewStatus = ReviewStatus.PENDING
    comment: str = ""
    updated_at: Optional[str] = None


class ReviewActionRequest(BaseModel):
    """Request body for POST /api/v1/claims/{claim_id}/approve or /reject."""

    comment: str = Field(
        default="",
        description="Reviewer comment (required for reject, duplicate approval, and >25,000 approval).",
    )


class ReviewDecisionRequest(BaseModel):
    """Request body when specifying both review status and comment."""

    status: ReviewStatus
    comment: str = Field(
        default="",
        description="Reviewer comment (required for reject, duplicate approval, and >25,000 approval).",
    )


class FlaggedClaim(BaseModel):
    """A claim enriched with its policy flags and persisted review decision."""

    claim: ClaimRecord
    flags: List[PolicyFlag]
    review: ReviewDecision


class PolicySummary(BaseModel):
    """Aggregated counts of flagged claims by review status."""

    total_claims: int
    total_flagged: int
    pending_count: int
    approved_count: int
    rejected_count: int
    duplicate_claims_count: int
    high_value_claims_count: int


class ApiResponse(BaseModel, Generic[DataT]):
    """Standard SpendSense API response envelope."""

    success: bool = True
    message: str
    data: Optional[DataT] = None
