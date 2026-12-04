"""Page 2: Spend Dashboard with interactive filters, KPI metrics, and Plotly visualizations."""

from __future__ import annotations

import html
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import plotly.graph_objects as go
import streamlit as st

FRONTEND_DIR = Path(__file__).resolve().parent.parent
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from utils.api_client import APIClientError, get_api_client  # noqa: E402
from utils.ui_helpers import (  # noqa: E402
    BRAND_TEAL,
    CHART_PALETTE,
    apply_plotly_theme,
    format_inr,
    format_inr_compact,
    handle_api_error,
    inject_custom_css,
    render_kpi_card,
    render_page_header,
    render_sidebar_chrome,
)


def _format_month_short(raw_month: Any) -> str:
    """Format month strings like '2026-09' into short chart labels ('Sep')."""
    text = str(raw_month or "").strip()
    if not text:
        return ""
    for fmt in ("%Y-%m", "%Y-%m-%d", "%B", "%B %Y"):
        try:
            return datetime.strptime(text, fmt).strftime("%b")
        except ValueError:
            continue
    return text[:3] if len(text) > 3 and text.isalpha() else text


def _format_month_filter_label(raw_month: str) -> str:
    """Format '2026-09' as 'September 2026' for filter dropdown display."""
    if raw_month == "All months":
        return raw_month
    try:
        return datetime.strptime(raw_month, "%Y-%m").strftime("%B %Y")
    except ValueError:
        return raw_month


def _render_category_donut(categories: list[dict[str, Any]]) -> None:
    """Render Spend by category donut chart with formatted INR legend."""
    st.markdown('<div class="ss-card-title">Spend by category</div>', unsafe_allow_html=True)
    if not categories:
        st.info("No category spending data available.")
        return

    sorted_cats = sorted(
        categories,
        key=lambda item: float(item.get("total_spend") or item.get("amount") or 0),
        reverse=True,
    )
    labels = [str(item.get("category") or "Uncategorised") for item in sorted_cats]
    values = [float(item.get("total_spend") or item.get("amount") or 0) for item in sorted_cats]
    colors = [CHART_PALETTE[idx % len(CHART_PALETTE)] for idx in range(len(labels))]

    chart_col, legend_col = st.columns([1, 1.15])
    with chart_col:
        fig = go.Figure(
            data=[
                go.Pie(
                    labels=labels,
                    values=values,
                    hole=0.62,
                    sort=False,
                    marker=dict(colors=colors, line=dict(color="#FFFFFF", width=2)),
                    textinfo="none",
                    hovertemplate="<b>%{label}</b><br>Spend: ₹%{value:,.0f}<br>Share: %{percent}<extra></extra>",
                )
            ]
        )
        fig.update_layout(showlegend=False)
        apply_plotly_theme(fig, height=270)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    with legend_col:
        rows_html: list[str] = []
        for idx, (label, val) in enumerate(zip(labels, values)):
            dot_color = colors[idx]
            rows_html.append(
                f"<div style='display:flex;align-items:center;justify-content:space-between;"
                f"padding:5px 0;font-size:13px;'>"
                f"<span style='display:flex;align-items:center;gap:8px;color:#374151;'>"
                f"<span style='width:9px;height:9px;border-radius:999px;background:{dot_color};"
                f"display:inline-block;'></span>{html.escape(label)}</span>"
                f"<span style='font-weight:600;color:#111827;'>{html.escape(format_inr_compact(val))}</span>"
                f"</div>"
            )
        st.markdown(f"<div style='padding-top:10px;'>{''.join(rows_html)}</div>", unsafe_allow_html=True)


def _render_department_bar(departments: list[dict[str, Any]]) -> None:
    """Render Spend by department vertical bar chart."""
    st.markdown('<div class="ss-card-title">Spend by department</div>', unsafe_allow_html=True)
    if not departments:
        st.info("No department spending data available.")
        return

    sorted_depts = sorted(
        departments,
        key=lambda item: str(item.get("department") or ""),
    )
    names = [str(item.get("department") or "Unknown") for item in sorted_depts]
    values = [float(item.get("total_spend") or item.get("amount") or 0) for item in sorted_depts]

    fig = go.Figure(
        data=[
            go.Bar(
                x=names,
                y=values,
                marker=dict(color=BRAND_TEAL, cornerradius=6),
                hovertemplate="<b>%{x}</b><br>Spend: ₹%{y:,.0f}<extra></extra>",
            )
        ]
    )
    fig.update_xaxes(showgrid=False, tickfont=dict(size=12, color="#4B5563"))
    fig.update_yaxes(
        gridcolor="#F1EFE8",
        tickprefix="₹",
        tickformat=",.0s",
        tickfont=dict(size=11, color="#6B7280"),
    )
    apply_plotly_theme(fig, height=270)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def _render_monthly_trend(monthly: list[dict[str, Any]]) -> None:
    """Render Monthly spend trend line chart."""
    st.markdown('<div class="ss-card-title">Monthly spend trend</div>', unsafe_allow_html=True)
    if not monthly:
        st.info("No monthly trend data available.")
        return

    months = [
        str(item.get("label") or _format_month_short(item.get("month")))
        for item in monthly
    ]
    values = [float(item.get("total_spend") or item.get("amount") or 0) for item in monthly]

    fig = go.Figure(
        data=[
            go.Scatter(
                x=months,
                y=values,
                mode="lines+markers",
                line=dict(color=BRAND_TEAL, width=2.5),
                marker=dict(size=8, color="#FFFFFF", line=dict(color=BRAND_TEAL, width=2)),
                hovertemplate="<b>%{x}</b><br>Total Spend: ₹%{y:,.0f}<extra></extra>",
            )
        ]
    )
    fig.update_xaxes(showgrid=False, tickfont=dict(size=12, color="#4B5563"))
    fig.update_yaxes(
        rangemode="tozero",
        gridcolor="#F1EFE8",
        tickprefix="₹",
        tickformat=",.0s",
        tickfont=dict(size=11, color="#6B7280"),
    )
    apply_plotly_theme(fig, height=265)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def _render_top_employees(top_employees: list[dict[str, Any]]) -> None:
    """Render Top 5 employees by spend progress bars."""
    st.markdown('<div class="ss-card-title">Top 5 employees by spend</div>', unsafe_allow_html=True)
    if not top_employees:
        st.info("No employee spending data available.")
        return

    top_five = sorted(
        top_employees,
        key=lambda emp: float(emp.get("total_spend") or emp.get("amount") or 0),
        reverse=True,
    )[:5]
    max_spend = max(float(emp.get("total_spend") or emp.get("amount") or 0) for emp in top_five) or 1.0

    rows_html: list[str] = []
    for rank, emp in enumerate(top_five, start=1):
        name = html.escape(str(emp.get("employee_name") or "Unknown"))
        dept = html.escape(str(emp.get("department") or ""))
        count = int(emp.get("claim_count") or emp.get("claims") or 0)
        spend = float(emp.get("total_spend") or emp.get("amount") or 0)
        pct = max(5, min(100, int(round((spend / max_spend) * 100))))

        meta_parts = [p for p in [dept, f"{count} claims" if count else ""] if p]
        meta_text = " · ".join(meta_parts)

        rows_html.append(
            f"""
            <div class="ss-emp-row">
                <div class="ss-emp-rank">{rank}</div>
                <div style="flex:1;min-width:0;">
                    <div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px;">
                        <span style="font-weight:600;font-size:13.5px;color:#111827;">{name}</span>
                        <span style="font-weight:700;font-size:13.5px;color:#111827;">{html.escape(format_inr(spend))}</span>
                    </div>
                    <div class="ss-emp-bar-bg">
                        <div class="ss-emp-bar-fill" style="width:{pct}%;"></div>
                    </div>
                    <div style="font-size:11.5px;color:#6B7280;margin-top:3px;">{meta_text}</div>
                </div>
            </div>
            """
        )
    st.markdown("".join(rows_html), unsafe_allow_html=True)


def render_page() -> None:
    """Render the Spend Dashboard page."""
    if not st.session_state.get("spendsense_configured"):
        st.set_page_config(
            page_title="SpendSense – Spend Dashboard",
            page_icon="📊",
            layout="wide",
            initial_sidebar_state="expanded",
        )
        inject_custom_css()
        render_sidebar_chrome()

    client = get_api_client()

    # Fetch unfiltered filter options
    dept_options: list[str] = ["All departments"]
    month_options: list[str] = ["All months"]
    try:
        base_summary = client.get_dashboard_summary()
        dept_options += base_summary.get("departments") or []
        month_options += base_summary.get("months") or []
    except APIClientError:
        pass

    head_col, dept_col, month_col = st.columns([3.2, 1.1, 1.1])
    with head_col:
        render_page_header("Spend Dashboard", "All charts and metrics follow the filters.")
    with dept_col:
        st.write("")
        selected_dept = st.selectbox(
            "Department",
            options=dept_options,
            label_visibility="collapsed",
            key="dash_dept_filter",
        )
    with month_col:
        st.write("")
        selected_month = st.selectbox(
            "Month",
            options=month_options,
            format_func=_format_month_filter_label,
            label_visibility="collapsed",
            key="dash_month_filter",
        )

    dept_param = None if selected_dept == "All departments" else selected_dept
    month_param = None if selected_month == "All months" else selected_month

    with st.spinner("Loading spend analytics..."):
        try:
            summary = client.get_dashboard_summary(department=dept_param, month=month_param)
            categories = client.get_category_breakdown(department=dept_param, month=month_param)
            departments = client.get_department_breakdown(department=dept_param, month=month_param)
            monthly = client.get_monthly_trend(department=dept_param, month=month_param)
        except APIClientError as exc:
            handle_api_error(exc, "loading spend dashboard")
            return

    total_spend = summary.get("total_spend") or 0
    total_claims = int(summary.get("total_claims") or 0)
    avg_claim = summary.get("avg_per_claim")
    if avg_claim is None:
        avg_claim = (float(total_spend) / total_claims) if total_claims else 0
    flagged_spend = summary.get("flagged_spend") or 0
    flagged_count = int(summary.get("flagged_claims_count") or 0)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("TOTAL SPEND", format_inr(total_spend), icon="₹", tone="teal")
    with k2:
        render_kpi_card("CLAIMS", f"{total_claims}", icon="▤", tone="teal")
    with k3:
        render_kpi_card("AVG PER CLAIM", format_inr(avg_claim), icon="↗", tone="teal")
    with k4:
        render_kpi_card(
            "FLAGGED SPEND",
            format_inr(flagged_spend),
            subtext=f"{flagged_count} claims with issues",
            icon="⚠",
            tone="red",
        )

    st.write("")

    row1_left, row1_right = st.columns(2)
    with row1_left:
        with st.container(border=True):
            _render_category_donut(categories)
    with row1_right:
        with st.container(border=True):
            _render_department_bar(departments)

    row2_left, row2_right = st.columns(2)
    with row2_left:
        with st.container(border=True):
            _render_monthly_trend(monthly)
    with row2_right:
        with st.container(border=True):
            top_employees = summary.get("top_employees") or []
            _render_top_employees(top_employees)


render_page()