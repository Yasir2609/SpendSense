"""Pydantic schemas for SpendSense Claims Explorer."""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class ClaimFlagSchema(BaseModel):
    """Represents a single policy or duplicate flag attached to a claim."""

    code: str = Field(..., description="Machine-readable rule code, e.g. CATEGORY_LIMIT_EXCEEDED or DUPLICATE_CLAIM")
    reason: str = Field(..., description="Human-readable explanation of why the claim was flagged")
    severity: Literal["high", "medium", "low"] = "medium"
    related_claim_ids: List[str] = Field(default_factory=list)


class ClaimOut(BaseModel):
    """Unified claim representation returned by Claims Explorer APIs."""

    claim_id: str
    employee_id: str
    employee_name: str
    department: str
    claim_date: str
    category: str = ""
    suggested_category: Optional[str] = None
    ai_categorised: bool = False
    merchant: str
    description: str
    amount_inr: int
    payment_mode: str
    flags: List[ClaimFlagSchema] = Field(default_factory=list)
    is_flagged: bool = False
    is_duplicate: bool = False
    duplicate_of: List[str] = Field(default_factory=list)
    review_status: Literal["Pending", "Approved", "Rejected"] = "Pending"
    review_comment: str = ""


class ClaimListResponse(BaseModel):
    """Filtered response for the Claims Explorer table."""

    total: int
    filtered_count: int
    total_amount_inr: int
    flagged_count: int
    duplicate_count: int
    uncategorised_count: int
    claims: List[ClaimOut]
