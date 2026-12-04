"""Unit and API tests for Member 2: Spend Dashboard backend."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.api.routes.dashboard import router as dashboard_router  # noqa: E402
from backend.app.services.dashboard_service import DashboardService  # noqa: E402

_test_app = FastAPI()
_test_app.include_router(dashboard_router)
client = TestClient(_test_app)


def test_dashboard_summary_unfiltered() -> None:
    resp = client.get("/api/v1/dashboard/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    data = body["data"]
    assert data["total_claims"] == 156
    assert data["total_spend"] == 406060
    assert data["missing_category_count"] == 8
    assert len(data["top_employees"]) == 5
    assert data["departments"] == ["Engineering", "Finance", "HR", "Marketing", "Sales"]
    assert data["months"] == ["2026-09", "2026-10", "2026-11"]


def test_dashboard_summary_with_department_and_month_filters() -> None:
    resp = client.get(
        "/api/v1/dashboard/summary",
        params={"department": "Engineering", "month": "2026-10"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert 0 < data["total_claims"] < 156
    assert 0 < data["total_spend"] < 406060
    assert all(emp["department"] == "Engineering" for emp in data["top_employees"])


def test_dashboard_category_breakdown() -> None:
    resp = client.get("/api/v1/dashboard/category")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    items = body["data"]
    assert len(items) == 9
    assert items[0]["total_spend"] >= items[-1]["total_spend"]
    assert any(item["category"] == "Uncategorised" for item in items)


def test_dashboard_department_and_monthly_endpoints() -> None:
    dept_resp = client.get("/api/v1/dashboard/department")
    assert dept_resp.status_code == 200
    depts = dept_resp.json()["data"]
    assert [d["department"] for d in depts] == [
        "Engineering",
        "Finance",
        "HR",
        "Marketing",
        "Sales",
    ]

    month_resp = client.get("/api/v1/dashboard/monthly")
    assert month_resp.status_code == 200
    months = month_resp.json()["data"]
    assert [m["month"] for m in months] == ["2026-09", "2026-10", "2026-11"]
    assert [m["label"] for m in months] == ["Sep", "Oct", "Nov"]


def test_dashboard_service_matches_total_across_breakdowns() -> None:
    svc = DashboardService()
    summary = svc.get_summary()
    cat_total = sum(item.total_spend for item in svc.get_category_breakdown())
    dept_total = sum(item.total_spend for item in svc.get_department_breakdown())
    month_total = sum(item.total_spend for item in svc.get_monthly_trend())
    assert summary.total_spend == cat_total == dept_total == month_total
