"""Natural language question parsing with deterministic spend calculations."""

from __future__ import annotations

import json
import re
from calendar import month_abbr, month_name
from collections import defaultdict
from typing import Any

from app.models.claim import Claim
from app.services.ai_service import AIServiceError, _call_llm_with_fallback, _extract_json_payload

ALLOWED_GROUPS = {"department", "category", "month", "employee", None}
ALLOWED_METRICS = {"spend", "claim_count"}


def _claim_month(value: str) -> str:
    """Normalize a stored claim date to YYYY-MM when possible."""
    match = re.match(r"^(\d{4}-\d{2})", value or "")
    return match.group(1) if match else "Unknown"


def _extract_question_plan(question: str) -> tuple[dict[str, Any], str]:
    prompt = (
        "Convert the user's expense-spending question into a calculation plan. "
        "Return JSON only with keys metric, group_by, category, department, month, "
        "sort_desc, limit. metric is spend or claim_count. group_by is department, "
        "category, month, employee, or null. Use null for unspecified filters. "
        "Month must be a month name or YYYY-MM. limit is an integer or null. "
        "Do not answer the question or calculate anything.\n"
        f"Question: {question}"
    )
    raw, provider = _call_llm_with_fallback(prompt, task_name="Ask SpendSense")
    plan = _extract_json_payload(raw)
    if plan.get("metric") not in ALLOWED_METRICS or plan.get("group_by") not in ALLOWED_GROUPS:
        raise AIServiceError("The question could not be mapped to a supported spending calculation.")
    limit = plan.get("limit")
    if limit is not None:
        try:
            plan["limit"] = max(1, min(int(limit), 20))
        except (TypeError, ValueError):
            plan["limit"] = None
    return plan, provider


def _calculate(claims: list[Claim], plan: dict[str, Any]) -> dict[str, Any]:
    filtered: list[Claim] = []
    category = str(plan.get("category") or "").strip().casefold()
    department = str(plan.get("department") or "").strip().casefold()
    month = str(plan.get("month") or "").strip().casefold()
    month_number = next(
        (f"-{number:02d}" for number in range(1, 13)
         if month in {month_name[number].casefold(), month_abbr[number].casefold()}),
        None,
    )
    month_year_match = re.search(
        r"(\d{4}).*(January|February|March|April|May|June|July|August|September|October|November|December)",
        month,
        flags=re.IGNORECASE,
    )
    if month_year_match:
        month_number = f"-{month_name.index(month_year_match.group(2).title()):02d}"
    for claim in claims:
        if category and category not in (claim.category or "").casefold():
            continue
        if department and department not in (claim.department or "").casefold():
            continue
        claim_month = _claim_month(claim.claim_date)
        if month:
            if month_number:
                if not claim_month.endswith(month_number):
                    continue
                if month_year_match and not claim_month.startswith(month_year_match.group(1)):
                    continue
            elif month not in claim_month.casefold() and month not in claim.claim_date.casefold():
                continue
        filtered.append(claim)

    metric = plan["metric"]
    group_by = plan.get("group_by")
    amount = lambda c: int(c.amount_inr or 0)
    if group_by is None:
        value = sum(amount(c) for c in filtered) if metric == "spend" else len(filtered)
        rows = [{metric: value}]
    else:
        groups: dict[str, list[Claim]] = defaultdict(list)
        for claim in filtered:
            if group_by == "department":
                key = claim.department or "Unknown"
            elif group_by == "category":
                key = claim.category or "Uncategorised"
            elif group_by == "month":
                key = _claim_month(claim.claim_date)
            else:
                key = claim.employee_name or "Unknown"
            groups[key].append(claim)
        rows = [
            {"name": key, metric: sum(amount(c) for c in items) if metric == "spend" else len(items)}
            for key, items in groups.items()
        ]
        rows.sort(key=lambda row: row[metric], reverse=bool(plan.get("sort_desc", True)))
        if plan.get("limit"):
            rows = rows[: plan["limit"]]
    return {"metric": metric, "group_by": group_by, "claim_count": len(filtered), "results": rows}


def answer_spending_question(question: str, claims: list[Claim]) -> dict[str, Any]:
    """Use the LLM to choose a calculation and explain code-computed figures."""
    plan, planner_provider = _extract_question_plan(question)
    calculation = _calculate(claims, plan)
    explanation_prompt = (
        "Answer the finance user's question briefly using only the supplied computed results. "
        "Do not recalculate, invent figures, or make claims beyond these results. "
        "Format INR amounts with ₹ and clearly say when there are no matching claims.\n"
        f"Question: {question}\nComputed results: {json.dumps(calculation, ensure_ascii=False)}"
    )
    answer, answer_provider = _call_llm_with_fallback(
        explanation_prompt,
        task_name="Ask SpendSense",
    )
    providers = list(dict.fromkeys([planner_provider, answer_provider]))
    return {"answer": answer.strip(), "calculation": calculation, "providers": providers}
