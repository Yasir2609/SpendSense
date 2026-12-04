"""Pandas aggregation service for Spend Dashboard analytics."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from backend.app.schemas.dashboard import (
    CategorySpendItem,
    DashboardSummaryData,
    DateRangeSchema,
    DepartmentSpendItem,
    EmployeeSpendItem,
    MonthlySpendItem,
)
from backend.app.schemas.review import ClaimRecord, PolicyFlag, ReviewDecision, ReviewStatus
from backend.app.services.duplicate_service import find_duplicate_groups
from backend.app.services.policy_service import (
    DEFAULT_CLAIMS_PATH,
    DEFAULT_POLICY_PATH,
    evaluate_all_claims,
    load_claims_from_csv,
    load_policy_rules,
)


def _format_month_label(month_ym: str) -> str:
    """Convert YYYY-MM into short month label (e.g., '2026-09' -> 'Sep')."""
    try:
        return datetime.strptime(month_ym, "%Y-%m").strftime("%b")
    except ValueError:
        return month_ym


def _normalize_month_filter(month_value: Optional[str]) -> Optional[str]:
    """Normalize filter inputs like 'Sep', 'September', or '2026-09'."""
    if not month_value:
        return None
    cleaned = month_value.strip()
    if not cleaned or cleaned.lower() == "all months":
        return None
    return cleaned


class DashboardService:
    """Computes filtered spend KPIs, breakdowns, and employee rankings using Pandas."""

    def __init__(
        self,
        claims_csv_path: Optional[Path] = None,
        policy_csv_path: Optional[Path] = None,
    ) -> None:
        self.claims_csv_path = claims_csv_path or DEFAULT_CLAIMS_PATH
        self.policy_csv_path = policy_csv_path or DEFAULT_POLICY_PATH

    def _load_claims_and_decisions(
        self,
    ) -> Tuple[List[ClaimRecord], Dict[str, ReviewDecision], int]:
        """Load claims (SQLite if available, else CSV), review decisions, and rule count."""
        rules, limits = load_policy_rules(self.policy_csv_path)
        decisions: Dict[str, ReviewDecision] = {}

        try:
            from backend.app.services.review_service import ReviewService

            review_svc = ReviewService(
                claims_csv_path=self.claims_csv_path,
                policy_csv_path=self.policy_csv_path,
            )
            claims = review_svc.load_claims()
            decisions = review_svc.get_all_decisions()
        except Exception:
            claims = load_claims_from_csv(self.claims_csv_path)

        return claims, decisions, len(rules)

    def _build_dataframe(
        self,
        department: Optional[str] = None,
        month: Optional[str] = None,
    ) -> Tuple[pd.DataFrame, List[str], List[str], int, int]:
        """Build a Pandas DataFrame of claims enriched with flags and review status."""
        claims, decisions, policy_rules_count = self._load_claims_and_decisions()
        _, limits = load_policy_rules(self.policy_csv_path)

        if not claims:
            return pd.DataFrame(), [], [], policy_rules_count, 0

        flags_map: Dict[str, List[PolicyFlag]] = evaluate_all_claims(claims, limits=limits)
        duplicate_groups = find_duplicate_groups(claims)

        records: List[dict] = []
        for claim in claims:
            claim_flags = flags_map.get(claim.claim_id, [])
            decision = decisions.get(claim.claim_id)
            status = decision.status.value if decision else ReviewStatus.PENDING.value
            month_ym = claim.claim_date[:7] if len(claim.claim_date) >= 7 else claim.claim_date
            month_label = _format_month_label(month_ym)
            is_missing_cat = not claim.category.strip()
            is_duplicate = claim.claim_id in duplicate_groups
            is_flagged = bool(claim_flags) or is_missing_cat

            records.append(
                {
                    "claim_id": claim.claim_id,
                    "employee_id": claim.employee_id,
                    "employee_name": claim.employee_name,
                    "department": claim.department,
                    "claim_date": claim.claim_date,
                    "month_ym": month_ym,
                    "month_label": month_label,
                    "category": claim.category.strip() or "Uncategorised",
                    "raw_category": claim.category.strip(),
                    "merchant": claim.merchant,
                    "amount_inr": int(claim.amount_inr),
                    "status": status,
                    "is_flagged": is_flagged,
                    "is_policy_or_dup_flagged": bool(claim_flags),
                    "is_missing_category": is_missing_cat,
                    "is_duplicate": is_duplicate,
                }
            )

        df = pd.DataFrame(records)
        all_departments = sorted(df["department"].dropna().unique().tolist())
        all_months = (
            df[["month_ym", "month_label"]]
            .drop_duplicates()
            .sort_values("month_ym")["month_ym"]
            .tolist()
        )

        # Estimate duplicate pairs in active slice later; also keep total pairs
        filtered_df = df.copy()
        if department and department.strip().lower() != "all departments":
            filtered_df = filtered_df[
                filtered_df["department"].str.lower() == department.strip().lower()
            ]

        norm_month = _normalize_month_filter(month)
        if norm_month:
            target = norm_month.lower()
            filtered_df = filtered_df[
                (filtered_df["month_ym"].str.lower() == target)
                | (filtered_df["month_label"].str.lower() == target)
            ]

        dup_pairs = len(
            {
                tuple(sorted([cid] + others))
                for cid, others in duplicate_groups.items()
                if cid in set(filtered_df["claim_id"].tolist())
            }
        )
        return filtered_df, all_departments, all_months, policy_rules_count, dup_pairs

    def get_summary(
        self,
        department: Optional[str] = None,
        month: Optional[str] = None,
    ) -> DashboardSummaryData:
        """Compute KPI summary, review counts, and top 5 employees."""
        df, all_depts, all_months, rules_count, dup_pairs = self._build_dataframe(
            department=department,
            month=month,
        )

        dataset_name = (
            self.claims_csv_path.name
            if self.claims_csv_path.exists()
            else "Active dataset"
        )

        if df.empty:
            return DashboardSummaryData(
                dataset_name=dataset_name,
                policy_rules_count=rules_count,
                total_claims=0,
                total_spend=0,
                avg_per_claim=0.0,
                flagged_spend=0,
                flagged_claims_count=0,
                flagged_pending_count=0,
                missing_category_count=0,
                duplicate_claims_count=0,
                duplicate_pairs_count=0,
                pending_count=0,
                approved_count=0,
                rejected_count=0,
                date_range=DateRangeSchema(start=None, end=None),
                top_employees=[],
                departments=all_depts,
                months=all_months,
            )

        total_claims = int(len(df))
        total_spend = int(df["amount_inr"].sum())
        avg_per_claim = round(total_spend / total_claims, 2) if total_claims else 0.0

        flagged_df = df[df["is_policy_or_dup_flagged"]]
        flagged_spend = int(flagged_df["amount_inr"].sum()) if not flagged_df.empty else 0
        flagged_claims_count = int(len(flagged_df))
        flagged_pending_count = int(
            len(flagged_df[flagged_df["status"] == ReviewStatus.PENDING.value])
        )

        missing_category_count = int(df["is_missing_category"].sum())
        duplicate_claims_count = int(df["is_duplicate"].sum())
        pending_count = int((df["status"] == ReviewStatus.PENDING.value).sum())
        approved_count = int((df["status"] == ReviewStatus.APPROVED.value).sum())
        rejected_count = int((df["status"] == ReviewStatus.REJECTED.value).sum())

        date_start = str(df["claim_date"].min())
        date_end = str(df["claim_date"].max())

        emp_grouped = (
            df.groupby(["employee_id", "employee_name", "department"], as_index=False)
            .agg(claim_count=("claim_id", "count"), total_spend=("amount_inr", "sum"))
            .sort_values("total_spend", ascending=False)
            .head(5)
        )
        top_employees = [
            EmployeeSpendItem(
                employee_id=str(row["employee_id"]),
                employee_name=str(row["employee_name"]),
                department=str(row["department"]),
                claim_count=int(row["claim_count"]),
                total_spend=int(row["total_spend"]),
            )
            for row in emp_grouped.to_dict(orient="records")
        ]

        return DashboardSummaryData(
            dataset_name=dataset_name,
            policy_rules_count=rules_count,
            total_claims=total_claims,
            total_spend=total_spend,
            avg_per_claim=avg_per_claim,
            flagged_spend=flagged_spend,
            flagged_claims_count=flagged_claims_count,
            flagged_pending_count=flagged_pending_count,
            missing_category_count=missing_category_count,
            duplicate_claims_count=duplicate_claims_count,
            duplicate_pairs_count=dup_pairs,
            pending_count=pending_count,
            approved_count=approved_count,
            rejected_count=rejected_count,
            date_range=DateRangeSchema(start=date_start, end=date_end),
            top_employees=top_employees,
            departments=all_depts,
            months=all_months,
        )

    def get_category_breakdown(
        self,
        department: Optional[str] = None,
        month: Optional[str] = None,
    ) -> List[CategorySpendItem]:
        """Return spend aggregated by category, sorted descending by spend."""
        df, *_ = self._build_dataframe(department=department, month=month)
        if df.empty:
            return []

        grouped = (
            df.groupby("category", as_index=False)
            .agg(total_spend=("amount_inr", "sum"), claim_count=("claim_id", "count"))
            .sort_values("total_spend", ascending=False)
        )
        return [
            CategorySpendItem(
                category=str(row["category"]),
                total_spend=int(row["total_spend"]),
                claim_count=int(row["claim_count"]),
            )
            for row in grouped.to_dict(orient="records")
        ]

    def get_department_breakdown(
        self,
        department: Optional[str] = None,
        month: Optional[str] = None,
    ) -> List[DepartmentSpendItem]:
        """Return spend aggregated by department, sorted alphabetically."""
        df, *_ = self._build_dataframe(department=department, month=month)
        if df.empty:
            return []

        grouped = (
            df.groupby("department", as_index=False)
            .agg(total_spend=("amount_inr", "sum"), claim_count=("claim_id", "count"))
            .sort_values("department", ascending=True)
        )
        return [
            DepartmentSpendItem(
                department=str(row["department"]),
                total_spend=int(row["total_spend"]),
                claim_count=int(row["claim_count"]),
            )
            for row in grouped.to_dict(orient="records")
        ]

    def get_monthly_trend(
        self,
        department: Optional[str] = None,
        month: Optional[str] = None,
    ) -> List[MonthlySpendItem]:
        """Return spend aggregated chronologically by month."""
        df, *_ = self._build_dataframe(department=department, month=month)
        if df.empty:
            return []

        grouped = (
            df.groupby(["month_ym", "month_label"], as_index=False)
            .agg(total_spend=("amount_inr", "sum"), claim_count=("claim_id", "count"))
            .sort_values("month_ym", ascending=True)
        )
        return [
            MonthlySpendItem(
                month=str(row["month_ym"]),
                label=str(row["month_label"]),
                total_spend=int(row["total_spend"]),
                claim_count=int(row["claim_count"]),
            )
            for row in grouped.to_dict(orient="records")
        ]
