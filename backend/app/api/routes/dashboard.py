"""FastAPI routes for Spend Dashboard (/api/v1/dashboard/*)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Query

from backend.app.schemas.dashboard import (
    CategorySpendItem,
    DashboardApiResponse,
    DashboardSummaryData,
    DepartmentSpendItem,
    MonthlySpendItem,
)
from backend.app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/api/v1/dashboard", tags=["Spend Dashboard"])

_dashboard_service = DashboardService()


@router.get("/summary", response_model=DashboardApiResponse[DashboardSummaryData])
def get_dashboard_summary(
    department: Optional[str] = Query(default=None),
    month: Optional[str] = Query(default=None),
) -> DashboardApiResponse[DashboardSummaryData]:
    """Return KPI summary, top employees, and available filter values."""
    summary = _dashboard_service.get_summary(department=department, month=month)
    return DashboardApiResponse(
        success=True,
        message="Dashboard summary retrieved successfully",
        data=summary,
    )


@router.get("/category", response_model=DashboardApiResponse[List[CategorySpendItem]])
def get_category_spend(
    department: Optional[str] = Query(default=None),
    month: Optional[str] = Query(default=None),
) -> DashboardApiResponse[List[CategorySpendItem]]:
    """Return total spend grouped by category."""
    breakdown = _dashboard_service.get_category_breakdown(department=department, month=month)
    return DashboardApiResponse(
        success=True,
        message="Category spend breakdown retrieved successfully",
        data=breakdown,
    )


@router.get("/department", response_model=DashboardApiResponse[List[DepartmentSpendItem]])
def get_department_spend(
    department: Optional[str] = Query(default=None),
    month: Optional[str] = Query(default=None),
) -> DashboardApiResponse[List[DepartmentSpendItem]]:
    """Return total spend grouped by department."""
    breakdown = _dashboard_service.get_department_breakdown(department=department, month=month)
    return DashboardApiResponse(
        success=True,
        message="Department spend breakdown retrieved successfully",
        data=breakdown,
    )


@router.get("/monthly", response_model=DashboardApiResponse[List[MonthlySpendItem]])
def get_monthly_spend(
    department: Optional[str] = Query(default=None),
    month: Optional[str] = Query(default=None),
) -> DashboardApiResponse[List[MonthlySpendItem]]:
    """Return total spend grouped chronologically by month."""
    trend = _dashboard_service.get_monthly_trend(department=department, month=month)
    return DashboardApiResponse(
        success=True,
        message="Monthly spend trend retrieved successfully",
        data=trend,
    )
