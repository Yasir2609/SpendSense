"""Shared UI theme, formatting helpers, and sidebar layout for SpendSense."""

from datetime import datetime
import html
import textwrap
from typing import Any
import streamlit as st

BRAND_TEAL = "#0F766E"
CHART_PALETTE = ["#0F766E", "#34A853", "#F59E0B", "#EF6C57", "#5267A5", "#35A9A0", "#9575CD"]

_MONTH_ABBR: dict[int, str] = {
    1: "Jan",
    2: "Feb",
    3: "Mar",
    4: "Apr",
    5: "May",
    6: "Jun",
    7: "Jul",
    8: "Aug",
    9: "Sept",
    10: "Oct",
    11: "Nov",
    12: "Dec",
}


def format_inr(amount: int | float | None) -> str:
    """Format an integer amount using Indian comma grouping (e.g. ₹4,06,060)."""
    if amount is None:
        return "₹0"
    value = int(round(amount))
    sign = "-" if value < 0 else ""
    digits = str(abs(value))
    if len(digits) <= 3:
        return f"{sign}₹{digits}"

    last_three = digits[-3:]
    rest = digits[:-3]
    groups: list[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    formatted_rest = ",".join(reversed(groups))
    return f"{sign}₹{formatted_rest},{last_three}"


def format_display_date(date_str: str | None) -> str:
    """Format YYYY-MM-DD as '01 Sept 2026' to match the SpendSense UI design."""
    if not date_str:
        return "—"
    try:
        parsed = datetime.strptime(date_str.strip(), "%Y-%m-%d")
        month_label = _MONTH_ABBR.get(parsed.month, parsed.strftime("%b"))
        return f"{parsed.day:02d} {month_label} {parsed.year}"
    except ValueError:
        return date_str


def format_date_range(start_date: str | None, end_date: str | None) -> str:
    """Format a start/end date pair for the Date Range KPI card."""
    if not start_date or not end_date:
        return "No data"
    return f"{format_display_date(start_date)} –<br>{format_display_date(end_date)}"


def inject_global_styles() -> None:
    """Inject consistent SpendSense styling matching the dark-teal & warm-canvas theme."""
    st.markdown(
        """
        <style>
        /* Main canvas */
        .stApp {
            background-color: #FAF9F6;
            color: #111827;
        }
        [data-testid="stAppViewContainer"] > .main .block-container {
            padding-top: 1.75rem;
            padding-bottom: 2.5rem;
            max-width: 1200px;
        }

        /* Hide default multipage nav so our branded sidebar nav is single source */
        [data-testid="stSidebarNav"] {
            display: none;
        }

        /* Dark forest-teal sidebar */
        section[data-testid="stSidebar"] {
            background-color: #0C2321;
            border-right: 1px solid #163633;
        }
        section[data-testid="stSidebar"] * {
            color: #DCE8E6;
        }
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
            display: flex;
            flex-direction: column;
            padding-top: 1.25rem;
        }

        /* Sidebar page links */
        section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] {
            border-radius: 10px;
            padding: 0.55rem 0.75rem;
            margin-bottom: 0.25rem;
            transition: background-color 0.15s ease;
        }
        section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover {
            background-color: #153834;
        }
        section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"][aria-current="page"] {
            background-color: #173F3B;
            font-weight: 600;
        }
        /* Streamlit's auto-generated multipage list can reappear on hosted builds. */
        [data-testid="stSidebarNav"] { display: none !important; }

        /* Brand block */
        .ss-brand {
            display: flex;
            align-items: center;
            gap: 0.75rem;
            padding: 0.25rem 0.4rem 1.25rem 0.4rem;
            border-bottom: 1px solid #1B3D39;
            margin-bottom: 1rem;
        }
        .ss-brand-icon {
            width: 38px;
            height: 38px;
            border-radius: 10px;
            background: linear-gradient(135deg, #10B981, #059669);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.15rem;
            color: #FFFFFF !important;
            flex-shrink: 0;
        }
        .ss-brand-title {
            font-size: 1.05rem;
            font-weight: 700;
            color: #FFFFFF !important;
            line-height: 1.15;
        }
        .ss-brand-sub {
            font-size: 0.74rem;
            color: #8FB3AE !important;
        }

        /* Sidebar footer card */
        .ss-sidebar-footer {
            margin-top: 2rem;
            padding: 0.85rem 0.9rem;
            background-color: #122F2C;
            border: 1px solid #1E4743;
            border-radius: 10px;
        }
        .ss-sidebar-footer-label {
            font-size: 0.72rem;
            color: #8FB3AE !important;
            margin-bottom: 0.2rem;
        }
        .ss-sidebar-footer-title {
            font-size: 0.88rem;
            font-weight: 600;
            color: #FFFFFF !important;
        }
        .ss-sidebar-footer-sub {
            font-size: 0.74rem;
            color: #9BBDB8 !important;
        }

        /* Header typography */
        .ss-page-title {
            font-size: 1.75rem;
            font-weight: 700;
            color: #111827;
            margin: 0;
            line-height: 1.2;
        }
        .ss-page-subtitle {
            font-size: 0.9rem;
            color: #6B7280;
            margin-top: 0.25rem;
        }

        /* White bordered cards */
        .ss-card {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 14px;
            padding: 1.1rem 1.2rem;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.03);
        }
        .ss-kpi-card {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 14px;
            padding: 1rem 1.1rem;
            min-height: 122px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.03);
        }
        .ss-kpi-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.5rem;
        }
        .ss-kpi-label {
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.05em;
            color: #6B7280;
            text-transform: uppercase;
        }
        .ss-kpi-icon {
            width: 28px;
            height: 28px;
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 0.85rem;
            flex-shrink: 0;
        }
        .ss-kpi-icon:empty { display: none; }
        .ss-kpi-value {
            font-size: 1.55rem;
            font-weight: 700;
            color: #111827;
            line-height: 1.2;
            margin-top: 0.45rem;
        }
        .ss-kpi-value-sm {
            font-size: 1.05rem;
            font-weight: 600;
            color: #111827;
            line-height: 1.35;
            margin-top: 0.45rem;
        }
        .ss-kpi-sub {
            font-size: 0.76rem;
            color: #6B7280;
            margin-top: 0.25rem;
        }

        /* File uploader card polish */
        [data-testid="stFileUploader"] label,
        [data-testid="stFileUploader"] label p {
            color: #111827 !important;
            font-weight: 600;
        }
        [data-testid="stFileUploader"] section {
            background-color: #FFFFFF;
            border: 1.5px dashed #C7D6D3;
            border-radius: 14px;
            padding: 1rem;
            color: #374151;
        }
        [data-testid="stFileUploader"] section small,
        [data-testid="stFileUploader"] section span {
            color: #6B7280 !important;
        }
        [data-testid="stFileUploader"] section button {
            background-color: #ECFDF5 !important;
            color: #065F46 !important;
            border: 1px solid #A7F3D0 !important;
        }
        [data-testid="stFileUploader"] section:hover {
            border-color: #10B981;
        }

        /* Crisp light buttons (secondary + primary) */
        .stButton > button {
            border-radius: 10px;
            font-weight: 600;
            background-color: #FFFFFF;
            color: #111827;
            border: 1px solid #D1D5DB;
        }
        .stButton > button:hover {
            background-color: #F3F4F6;
            border-color: #9CA3AF;
            color: #111827;
        }
        .stButton > button[kind="primary"] {
            background-color: #059669;
            color: #FFFFFF;
            border: 1px solid #059669;
        }
        .stButton > button[kind="primary"]:hover {
            background-color: #047857;
            border-color: #047857;
            color: #FFFFFF;
        }

        /* Light bordered containers & expanders */
        [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF;
            border-radius: 14px;
            border-color: #E5E7EB;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def inject_custom_css() -> None:
    """Compatibility entry point used by the dashboard and policy screens."""
    inject_global_styles()


def render_sidebar_chrome() -> None:
    """Render the common navigation on pages that do not load overview data."""
    try:
        from utils.api_client import get_overview

        result = get_overview()
        data = result.get("data") or {}
        total = int(data.get("total_claims") or 0)
        label = "Saved SQLite dataset" if total else "No dataset loaded"
    except Exception:
        total, label = 0, "Backend unavailable"
    render_sidebar(total_claims=total, dataset_label=label)


def format_inr_compact(amount: int | float) -> str:
    """Format a chart amount compactly in INR."""
    value = float(amount or 0)
    if abs(value) >= 10_000_000:
        return f"₹{value / 10_000_000:.1f}Cr"
    if abs(value) >= 100_000:
        return f"₹{value / 100_000:.1f}L"
    if abs(value) >= 1_000:
        return f"₹{value / 1_000:.1f}K"
    return format_inr(value)


def apply_plotly_theme(fig: Any, height: int = 280) -> None:
    """Apply the SpendSense chart palette and shared layout defaults."""
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=12, b=8),
        font=dict(family="sans-serif", color="#374151"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=CHART_PALETTE,
    )


def render_page_header(title: str, subtitle: str = "") -> None:
    st.markdown(f'<h1 class="ss-page-title">{html.escape(title)}</h1>', unsafe_allow_html=True)
    if subtitle:
        st.caption(subtitle)


def handle_api_error(exc: Exception, task: str = "loading data") -> None:
    st.error(f"Could not finish {task}: {exc}")


def render_sidebar(
    total_claims: int = 0,
    dataset_label: str = "No dataset loaded",
) -> None:
    """Render the shared SpendSense dark-teal sidebar navigation and dataset status."""
    safe_label = html.escape(dataset_label)
    with st.sidebar:
        st.markdown(
            textwrap.dedent(
                """
                <div class="ss-brand">
                <div class="ss-brand-icon">SS</div>
                <div>
                <div class="ss-brand-title">SpendSense</div>
                <div class="ss-brand-sub">Expense Claim Analyser</div>
                </div>
                </div>
                """
            ).strip(),
            unsafe_allow_html=True,
        )

        st.page_link("pages/1_Upload_Overview.py", label="Overview")
        st.page_link("pages/2_Spend_Dashboard.py", label="Spend Dashboard")
        st.page_link("pages/3_Claims_Explorer.py", label="Claims Explorer")
        st.page_link("pages/4_Policy_Review.py", label="Policy Review")
        st.page_link("pages/5_Ask_SpendSense.py", label="Ask SpendSense")

        st.markdown(
            textwrap.dedent(
                f"""
                <div class="ss-sidebar-footer">
                <div class="ss-sidebar-footer-label">Active dataset</div>
                <div class="ss-sidebar-footer-title">{safe_label}</div>
                <div class="ss-sidebar-footer-sub">{total_claims} claims · Finance Reviewer</div>
                </div>
                """
            ).strip(),
            unsafe_allow_html=True,
        )


def render_kpi_card(
    label: str,
    value_html: str,
    icon: str = "",
    icon_bg: str = "#ECFDF5",
    icon_color: str = "#059669",
    subtext: str = "",
    compact_value: bool = False,
    tone: str | None = None,
) -> None:
    """Render a single white KPI card matching the Upload & Overview mockup."""
    value_class = "ss-kpi-value-sm" if compact_value else "ss-kpi-value"
    safe_label = html.escape(label)
    sub_html = (
        f'<div class="ss-kpi-sub">{html.escape(subtext)}</div>'
        if subtext
        else ""
    )
    # Render each KPI component through Streamlit so HTML parser boundaries
    # cannot leak closing tags into the visible card content.
    tone_colors = {"teal": "#0F766E", "red": "#DC2626"}
    value_color = tone_colors.get(tone or "", icon_color)
    with st.container(border=True):
        if icon:
            st.caption(icon)
        st.markdown(f"**{safe_label}**")
        st.markdown(f'<div class="{value_class}" style="color:{value_color}">{value_html}</div>', unsafe_allow_html=True)
        if subtext:
            st.caption(subtext)
