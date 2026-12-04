"""Shared UI theme, formatting helpers, and reusable components for SpendSense."""

from __future__ import annotations

import html
from datetime import datetime
from typing import Any, Optional

import plotly.graph_objects as go
import streamlit as st

from utils.api_client import APIClientError, get_api_client

BRAND_TEAL: str = "#0D6E68"
BRAND_TEAL_LIGHT: str = "#14B8A6"
SIDEBAR_BG: str = "#081C20"
CANVAS_BG: str = "#F8F7F3"
CARD_BORDER: str = "#E8E5DC"
TEXT_PRIMARY: str = "#111827"
TEXT_MUTED: str = "#6B7280"

CHART_PALETTE: list[str] = [
    "#0D5C56",
    "#C88A2B",
    "#3B73C4",
    "#D45454",
    "#579C6F",
    "#8E5CB8",
    "#39A0A8",
    "#64748B",
    "#0F766E",
]

VALID_CATEGORIES: list[str] = [
    "Meals",
    "Travel - Local",
    "Travel - Air",
    "Hotel",
    "Internet & Phone",
    "Office Supplies",
    "Software & Subscriptions",
    "Client Entertainment",
]

STATUS_STYLES: dict[str, tuple[str, str, str]] = {
    "approved": ("#ECFDF5", "#047857", "#A7F3D0"),
    "pending": ("#FFFBEB", "#B45309", "#FDE68A"),
    "rejected": ("#FEF2F2", "#DC2626", "#FECACA"),
}

FLAG_STYLES: dict[str, tuple[str, str, str, str]] = {
    "policy violation": ("#FFFBEB", "#B45309", "#FDE68A", "⚠"),
    "high value": ("#FEF2F2", "#DC2626", "#FECACA", "◆"),
    "duplicate": ("#EFF6FF", "#2563EB", "#BFDBFE", "❐"),
    "missing category": ("#F3F4F6", "#4B5563", "#E5E7EB", "🏷"),
}


def inject_custom_css() -> None:
    """Inject SpendSense global styling into the Streamlit app."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}

        .stApp {{
            background-color: {CANVAS_BG};
            color: {TEXT_PRIMARY};
        }}

        header[data-testid="stHeader"] {{
            background-color: {CANVAS_BG};
        }}

        .block-container {{
            padding-top: 2.5rem;
            padding-bottom: 2.5rem;
            max-width: 1380px;
        }}

        /* Sidebar Styling */
        section[data-testid="stSidebar"] {{
            background-color: {SIDEBAR_BG};
            border-right: 1px solid #102B30;
        }}

        section[data-testid="stSidebar"] * {{
            color: #E2E8F0;
        }}

        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] {{
            border-radius: 8px;
            margin: 2px 10px;
            padding: 8px 12px;
            transition: background-color 0.15s ease;
        }}

        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"]:hover {{
            background-color: #102D33;
        }}

        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-current="page"] {{
            background-color: #12363C;
            border-left: 3px solid {BRAND_TEAL_LIGHT};
        }}

        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-current="page"] span {{
            color: #FFFFFF !important;
            font-weight: 600;
        }}

        /* Brand & Footer in Sidebar */
        .ss-brand {{
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 6px 8px 18px 8px;
            border-bottom: 1px solid #15343A;
            margin-bottom: 10px;
        }}

        .ss-brand-icon {{
            width: 34px;
            height: 34px;
            border-radius: 9px;
            background: linear-gradient(135deg, #14B8A6, #0D6E68);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 18px;
            color: #FFFFFF !important;
            font-weight: 700;
            flex-shrink: 0;
        }}

        .ss-brand-title {{
            font-size: 16px;
            font-weight: 700;
            color: #FFFFFF !important;
            line-height: 1.2;
        }}

        .ss-brand-sub {{
            font-size: 11px;
            color: #94A3B8 !important;
            margin-top: 2px;
        }}

        .ss-sidebar-badge {{
            background-color: #134E4A;
            border: 1px solid #1E6B65;
            border-radius: 10px;
            padding: 10px 12px;
            margin: 10px 4px 4px 4px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            font-size: 12px;
        }}

        .ss-sidebar-badge-pill {{
            background-color: {BRAND_TEAL_LIGHT};
            color: #042F2E !important;
            font-weight: 700;
            border-radius: 999px;
            padding: 2px 9px;
            font-size: 11px;
        }}

        .ss-sidebar-footer {{
            border-top: 1px solid #15343A;
            padding: 14px 8px 4px 8px;
            margin-top: 16px;
        }}

        .ss-sidebar-footer-label {{
            font-size: 11px;
            color: #94A3B8 !important;
        }}

        .ss-sidebar-footer-name {{
            font-size: 13px;
            font-weight: 600;
            color: #FFFFFF !important;
            margin-top: 2px;
        }}

        .ss-sidebar-footer-meta {{
            font-size: 11px;
            color: #94A3B8 !important;
            margin-top: 2px;
        }}

        /* Page Headers */
        .ss-page-title {{
            font-size: 28px;
            font-weight: 700;
            color: {TEXT_PRIMARY};
            letter-spacing: -0.02em;
            margin-bottom: 2px;
        }}

        .ss-page-subtitle {{
            font-size: 13.5px;
            color: {TEXT_MUTED};
            margin-bottom: 18px;
        }}

        /* Cards & KPIs */
        .ss-kpi-card {{
            background-color: #FFFFFF;
            border: 1px solid {CARD_BORDER};
            border-radius: 12px;
            padding: 16px 18px;
            box-shadow: 0 1px 2px rgba(17, 24, 39, 0.03);
            min-height: 108px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }}

        .ss-kpi-top {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
        }}

        .ss-kpi-label {{
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            color: {TEXT_MUTED};
        }}

        .ss-kpi-icon {{
            width: 28px;
            height: 28px;
            border-radius: 8px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 13px;
            font-weight: 600;
        }}

        .ss-kpi-value {{
            font-size: 26px;
            font-weight: 700;
            color: {TEXT_PRIMARY};
            line-height: 1.2;
            margin-top: 8px;
        }}

        .ss-kpi-sub {{
            font-size: 12px;
            color: {TEXT_MUTED};
            margin-top: 4px;
        }}

        .ss-card {{
            background-color: #FFFFFF;
            border: 1px solid {CARD_BORDER};
            border-radius: 12px;
            padding: 18px 20px;
            box-shadow: 0 1px 2px rgba(17, 24, 39, 0.03);
            margin-bottom: 16px;
        }}

        .ss-card-title {{
            font-size: 15.5px;
            font-weight: 600;
            color: {TEXT_PRIMARY};
            margin-bottom: 10px;
        }}

        /* Badges */
        .ss-badge {{
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 11.5px;
            font-weight: 600;
            line-height: 1.5;
            white-space: nowrap;
        }}

        /* Queue Claim Card */
        .ss-queue-item {{
            background-color: #FFFFFF;
            border: 1px solid {CARD_BORDER};
            border-radius: 10px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }}

        .ss-queue-item-selected {{
            background-color: #F2FBF9;
            border: 1.5px solid {BRAND_TEAL};
            border-radius: 10px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }}

        .ss-flag-row {{
            display: flex;
            align-items: flex-start;
            gap: 8px;
            margin-top: 6px;
            font-size: 12.5px;
            color: #4B5563;
        }}

        /* Table styling */
        .ss-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
        }}

        .ss-table th {{
            text-align: left;
            font-size: 11.5px;
            font-weight: 600;
            color: {TEXT_MUTED};
            padding: 10px 10px;
            border-bottom: 1px solid {CARD_BORDER};
            background-color: #FCFCFA;
        }}

        .ss-table td {{
            padding: 10px 10px;
            border-bottom: 1px solid #F3F1EA;
            vertical-align: middle;
        }}

        .ss-table tr:hover td {{
            background-color: #FAF9F5;
        }}

        /* Top Employees Bar */
        .ss-emp-row {{
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 14px;
        }}

        .ss-emp-rank {{
            width: 24px;
            height: 24px;
            border-radius: 999px;
            background-color: #E6F4F1;
            color: {BRAND_TEAL};
            font-size: 12px;
            font-weight: 700;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}

        .ss-emp-bar-bg {{
            height: 6px;
            background-color: #EFECE3;
            border-radius: 999px;
            overflow: hidden;
            margin-top: 5px;
        }}

        .ss-emp-bar-fill {{
            height: 100%;
            background-color: {BRAND_TEAL};
            border-radius: 999px;
        }}

        /* Streamlit primary button override */
        div.stButton > button[kind="primary"] {{
            background-color: {BRAND_TEAL};
            border-color: {BRAND_TEAL};
            color: #FFFFFF;
            font-weight: 600;
            border-radius: 8px;
        }}

        div.stButton > button[kind="primary"]:hover {{
            background-color: #0A5853;
            border-color: #0A5853;
        }}

        div.stButton > button[kind="secondary"] {{
            border-radius: 8px;
            border-color: #D6D3C9;
            font-weight: 500;
        }}

        /* Uploader card polish */
        [data-testid="stFileUploader"] section {{
            background-color: #FFFFFF;
            border: 1.5px dashed #D6D3C9;
            border-radius: 12px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def format_inr(amount: Any) -> str:
    """Format a numeric amount using Indian comma grouping (e.g., ₹5,75,460)."""
    if amount is None or amount == "":
        return "₹0"
    try:
        numeric = float(amount)
    except (TypeError, ValueError):
        return f"₹{amount}"

    negative = numeric < 0
    numeric = abs(numeric)
    whole = int(round(numeric))
    s = str(whole)
    if len(s) <= 3:
        formatted = s
    else:
        last_three = s[-3:]
        remaining = s[:-3]
        groups: list[str] = []
        while len(remaining) > 2:
            groups.insert(0, remaining[-2:])
            remaining = remaining[:-2]
        if remaining:
            groups.insert(0, remaining)
        formatted = ",".join(groups) + "," + last_three
    prefix = "-₹" if negative else "₹"
    return f"{prefix}{formatted}"


def format_inr_compact(amount: Any) -> str:
    """Format large INR values compactly (e.g., ₹1.86 L, ₹91.2K)."""
    try:
        val = float(amount or 0)
    except (TypeError, ValueError):
        return "₹0"
    if abs(val) >= 100000:
        return f"₹{val / 100000:.2f} L"
    if abs(val) >= 1000:
        return f"₹{val / 1000:.1f}K"
    return format_inr(val)


def format_date_display(date_value: Any) -> str:
    """Format ISO date string YYYY-MM-DD into '01 Sept 2026'."""
    if not date_value:
        return "-"
    raw = str(date_value).strip()[:10]
    try:
        parsed = datetime.strptime(raw, "%Y-%m-%d")
        month_name = parsed.strftime("%b")
        if month_name == "Sep":
            month_name = "Sept"
        return f"{parsed.strftime('%d')} {month_name} {parsed.strftime('%Y')}"
    except ValueError:
        return str(date_value)


def render_page_header(title: str, subtitle: str = "") -> None:
    """Render consistent top page heading and subtitle."""
    safe_title = html.escape(title)
    safe_sub = html.escape(subtitle)
    sub_html = f'<div class="ss-page-subtitle">{safe_sub}</div>' if safe_sub else ""
    st.markdown(
        f'<div class="ss-page-title">{safe_title}</div>{sub_html}',
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    subtext: str = "",
    icon: str = "",
    tone: str = "teal",
) -> None:
    """Render a styled KPI metric card matching the SpendSense design."""
    tone_colors: dict[str, tuple[str, str]] = {
        "teal": ("#E6F4F1", "#0D6E68"),
        "amber": ("#FEF3C7", "#D97706"),
        "red": ("#FEE2E2", "#DC2626"),
        "blue": ("#DBEAFE", "#2563EB"),
        "green": ("#DCFCE7", "#059669"),
        "neutral": ("#F3F4F6", "#4B5563"),
    }
    icon_bg, icon_fg = tone_colors.get(tone, tone_colors["teal"])
    icon_html = (
        f'<span class="ss-kpi-icon" style="background:{icon_bg};color:{icon_fg};">'
        f"{html.escape(icon)}</span>"
        if icon
        else ""
    )
    sub_html = f'<div class="ss-kpi-sub">{html.escape(subtext)}</div>' if subtext else ""

    st.markdown(
        f"""
        <div class="ss-kpi-card">
            <div class="ss-kpi-top">
                <span class="ss-kpi-label">{html.escape(label)}</span>
                {icon_html}
            </div>
            <div class="ss-kpi-value">{html.escape(value)}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_badge(status: Optional[str]) -> str:
    """Return HTML pill badge for Pending / Approved / Rejected status."""
    clean = (status or "Pending").strip()
    bg, fg, border = STATUS_STYLES.get(clean.lower(), STATUS_STYLES["pending"])
    return (
        f'<span class="ss-badge" style="background:{bg};color:{fg};border:1px solid {border};">'
        f"● {html.escape(clean)}</span>"
    )


def extract_flag_info(flag: Any) -> tuple[str, str]:
    """Normalize a flag item (dict or str) into (flag_label, reason_text)."""
    if isinstance(flag, dict):
        label = str(
            flag.get("flag_type")
            or flag.get("type")
            or flag.get("label")
            or flag.get("name")
            or "Flagged"
        ).strip()
        reason = str(flag.get("reason") or flag.get("message") or flag.get("detail") or "").strip()
        return label, reason
    label = str(flag).strip()
    return label, ""


def render_flag_badge(label: str) -> str:
    """Return an HTML pill badge for a single policy/duplicate/missing flag."""
    key = label.lower().strip()
    bg, fg, border, symbol = FLAG_STYLES.get(key, ("#FFFBEB", "#B45309", "#FDE68A", "⚠"))
    return (
        f'<span class="ss-badge" style="background:{bg};color:{fg};border:1px solid {border};">'
        f"{symbol} {html.escape(label)}</span>"
    )


def render_flag_badges(flags: Any) -> str:
    """Return concatenated HTML badges for a claim's flags list."""
    if not flags:
        return ""
    if isinstance(flags, str):
        flags = [flags]
    badges = [render_flag_badge(extract_flag_info(item)[0]) for item in flags]
    return " ".join(badges)


def render_sidebar_chrome(summary: Optional[dict[str, Any]] = None) -> None:
    """Render SpendSense brand header, flagged count pill, and active dataset footer."""
    with st.sidebar:
        st.markdown(
            """
            <div class="ss-brand">
                <div class="ss-brand-icon">₹</div>
                <div>
                    <div class="ss-brand-title">SpendSense</div>
                    <div class="ss-brand-sub">Expense Claim Analyser</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Sidebar summary widgets are placed after st.navigation items when called at bottom
    if summary is not None:
        flagged_pending = (
            summary.get("flagged_pending_count")
            or summary.get("flagged_claims_count")
            or 0
        )
        total_claims = summary.get("total_claims") or 0
        dataset_name = summary.get("dataset_name") or (
            "Active dataset" if total_claims else "No dataset loaded"
        )

        with st.sidebar:
            if flagged_pending:
                st.markdown(
                    f"""
                    <div class="ss-sidebar-badge">
                        <span>Flagged queue</span>
                        <span class="ss-sidebar-badge-pill">{int(flagged_pending)}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            st.markdown(
                f"""
                <div class="ss-sidebar-footer">
                    <div class="ss-sidebar-footer-label">Active dataset</div>
                    <div class="ss-sidebar-footer-name">{html.escape(str(dataset_name))}</div>
                    <div class="ss-sidebar-footer-meta">{int(total_claims)} claims · Finance Reviewer</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def fetch_sidebar_summary_safe() -> Optional[dict[str, Any]]:
    """Fetch dashboard summary silently for sidebar status without blocking page load."""
    try:
        client = get_api_client()
        return client.get_dashboard_summary()
    except APIClientError:
        return None


def handle_api_error(error: Exception, context: str = "operation") -> None:
    """Display a clean, user-friendly error message without leaking internals."""
    if isinstance(error, APIClientError):
        st.error(f"Could not complete {context}: {error.message}")
    else:
        st.error(f"Unexpected error during {context}. Please check the backend connection and try again.")


def apply_plotly_theme(fig: go.Figure, height: int = 320) -> go.Figure:
    """Apply consistent SpendSense styling to Plotly charts."""
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=16, t=16, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=TEXT_PRIMARY, size=12),
        hoverlabel=dict(bgcolor="#111827", font_color="#FFFFFF", font_size=12),
    )
    return fig
