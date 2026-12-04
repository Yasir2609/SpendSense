"""Pydantic schemas for Spend Dashboard endpoints (/api/v1/dashboard/*)."""

from __future__ import annotations

from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel

DataT = TypeVar("DataT")


class DashboardApiResponse(BaseModel, Generic[DataT]):
    """Standard SpendSense JSON response envelope."""

    success: bool = True
    message: str
    data: DataT


class DateRangeSchema(BaseModel):
    """Start and end ISO dates for the active claim set."""

    start: Optional[str] = None
    end: Optional[str] = None


class EmployeeSpendItem(BaseModel):
    """Aggregated spend metrics for a single employee."""

    employee_id: str
    employee_name: str
    department: str
    claim_count: int
    total_spend: int


class DashboardSummaryData(BaseModel):
    """Top-level KPIs, date range, filter options, and top employees."""

    dataset_name: str
    policy_rules_count: int
    total_claims: int
    total_spend: int
    avg_per_claim: float
    flagged_spend: int
    flagged_claims_count: int
    flagged_pending_count: int
    missing_category_count: int
    duplicate_claims_count: int
    duplicate_pairs_count: int
    pending_count: int
    approved_count: int
    rejected_count: int
    date_range: DateRangeSchema
    top_employees: List[EmployeeSpendItem]
    departments: List[str]
    months: List[str]


class CategorySpendItem(BaseModel):
    """Aggregated spend for one expense category."""

    category: str
    total_spend: int
    claim_count: int


class DepartmentSpendItem(BaseModel):
    """Aggregated spend for one department."""

    department: str
    total_spend: int
    claim_count: int


class MonthlySpendItem(BaseModel):
    """Aggregated spend for a single month."""

    month: str
    label: str
    total_spend: int
    claim_count: int
