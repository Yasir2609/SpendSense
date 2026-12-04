"""Streamlit screen for Member 4: Policy Review (UI only via api_client)."""

import html
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import streamlit as st

FRONTEND_DIR = Path(__file__).resolve().parents[1]
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from utils.api_client import (  # noqa: E402
    approve_claim,
    get_policy_flags,
    get_policy_rules,
    get_policy_summary,
    reject_claim,
    reset_all_claims,
    reset_claim,
)

STATUS_TABS = ["Pending", "Approved", "Rejected", "All"]


def _format_date(raw_date: str) -> str:
    """Format YYYY-MM-DD into DD Mon YYYY for display."""
    try:
        return datetime.strptime(raw_date, "%Y-%m-%d").strftime("%d %b %Y")
    except ValueError:
        return raw_date


def _status_badge_html(status: str) -> str:
    """Render a status pill badge matching the SpendSense design."""
    safe_status = html.escape(status)
    if status == "Approved":
        return f'<span class="ss-pill ss-pill-approved">&#10003; {safe_status}</span>'
    if status == "Rejected":
        return f'<span class="ss-pill ss-pill-rejected">&#10005; {safe_status}</span>'
    return f'<span class="ss-pill ss-pill-pending">&#9679; {safe_status}</span>'


def _flag_badge_html(rule_code: str) -> str:
    """Render a category/violation pill badge for a flag."""
    if rule_code == "DUPLICATE":
        return '<span class="ss-flag-badge ss-flag-dup">&#10697; Duplicate</span>'
    if rule_code == "FINANCE_REVIEW":
        return '<span class="ss-flag-badge ss-flag-high">&#9670; High Value</span>'
    return '<span class="ss-flag-badge ss-flag-policy">&#9888; Policy Violation</span>'


def _inject_styles() -> None:
    """Inject clean SpendSense light-card styling with high-contrast text."""
    st.markdown(
        """
        <style>
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {
            background-color: #F2F4F1 !important;
            color: #111827 !important;
            scrollbar-gutter: stable;
        }
        [data-testid="stHeader"] {
            background-color: #F2F4F1 !important;
        }
        .stDeployButton,
        .stAppDeployButton,
        [data-testid="stAppDeployButton"],
        #MainMenu,
        [data-testid="stMainMenu"] {
            display: none !important;
        }
        [data-testid="stExpandSidebarButton"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapseButton"] {
            visibility: visible !important;
            opacity: 1 !important;
        }
        [data-testid="stExpandSidebarButton"] button,
        [data-testid="collapsedControl"] button {
            background-color: #FFFFFF !important;
            color: #111827 !important;
            border: 1px solid #D1D5DB !important;
            border-radius: 8px !important;
        }
        [data-testid="stExpandSidebarButton"] svg,
        [data-testid="collapsedControl"] svg {
            fill: #111827 !important;
            color: #111827 !important;
        }
        [data-testid="stMain"] p,
        [data-testid="stMain"] span,
        [data-testid="stMain"] label,
        [data-testid="stMain"] li,
        [data-testid="stMain"] h1,
        [data-testid="stMain"] h2,
        [data-testid="stMain"] h3 {
            color: #111827;
        }
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] * {
            color: #374151 !important;
            opacity: 1 !important;
        }
        .ss-decision-reason {
            font-size: 0.86rem;
            color: #374151 !important;
            line-height: 1.45;
            margin: 0.25rem 0 0.45rem 0;
        }
        [data-testid="stSidebar"] {
            background-color: #0B1F1D !important;
        }
        [data-testid="stSidebar"] * {
            color: #E2E8F0 !important;
        }
        .block-container {
            padding-top: 1.75rem;
            padding-bottom: 2rem;
            max-width: 1240px;
        }
        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .ss-panel-header),
        div:has(> [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] .ss-panel-header) {
            background-color: #FFFFFF !important;
            border: 1px solid #E5E7EB !important;
            border-radius: 14px !important;
            box-shadow: 0 1px 3px rgba(16, 24, 40, 0.05) !important;
        }
        [data-testid="stAlert"],
        [data-testid="stAlertContainer"] {
            background-color: #EFF6FF !important;
            border: 1px solid #BFDBFE !important;
            border-radius: 10px !important;
            color: #1E3A8A !important;
        }
        [data-testid="stAlert"] *,
        [data-testid="stAlertContainer"] * {
            color: #1E3A8A !important;
        }
        .ss-flash-ok {
            background-color: #DCFCE7;
            border: 1px solid #86EFAC;
            color: #14532D !important;
            border-radius: 10px;
            padding: 0.75rem 1rem;
            font-size: 0.92rem;
            font-weight: 600;
            margin-bottom: 0.9rem;
        }
        .ss-flash-err {
            background-color: #FEE2E2;
            border: 1px solid #FCA5A5;
            color: #7F1D1D !important;
            border-radius: 10px;
            padding: 0.75rem 1rem;
            font-size: 0.92rem;
            font-weight: 600;
            margin-bottom: 0.9rem;
        }
        [data-testid="stExpander"],
        [data-testid="stExpander"] details,
        [data-testid="stExpanderDetails"] {
            background-color: #FFFFFF !important;
            border-radius: 12px !important;
        }
        [data-testid="stExpander"] {
            border: 1px solid #E5E7EB !important;
            box-shadow: 0 1px 3px rgba(16, 24, 40, 0.05) !important;
        }
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary * {
            color: #111827 !important;
        }
        .stTextArea label,
        .stTextArea label * {
            color: #111827 !important;
            font-weight: 600 !important;
        }
        .stTextArea textarea {
            background-color: #FFFFFF !important;
            color: #111827 !important;
            caret-color: #0D5C4B !important;
            border: 1px solid #D1D5DB !important;
            border-radius: 10px !important;
        }
        .stTextArea textarea::placeholder {
            color: #6B7280 !important;
            opacity: 1 !important;
        }
        .ss-page-title {
            font-size: 1.85rem;
            font-weight: 700;
            color: #111827 !important;
            margin: 0;
            line-height: 1.2;
        }
        .ss-page-sub {
            font-size: 0.92rem;
            color: #4B5563 !important;
            margin-top: 0.25rem;
            margin-bottom: 1.15rem;
        }
        .ss-kpi-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 14px;
            padding: 1rem 1.2rem;
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            box-shadow: 0 1px 3px rgba(16, 24, 40, 0.05);
        }
        .ss-kpi-card-pending { background: #FFFDF7; border-color: #FDE68A; }
        .ss-kpi-card-approved { background: #F5FCF8; border-color: #BBF7D0; }
        .ss-kpi-card-rejected { background: #FFF8F8; border-color: #FECACA; }
        .ss-kpi-label {
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.06em;
            color: #6B7280 !important;
            text-transform: uppercase;
            margin-bottom: 0.45rem;
        }
        .ss-kpi-value {
            font-size: 1.9rem;
            font-weight: 700;
            color: #111827 !important;
            line-height: 1;
        }
        .ss-kpi-icon {
            width: 30px;
            height: 30px;
            border-radius: 999px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.9rem;
            font-weight: 700;
        }
        .ss-kpi-pending { background: #FEF3C7; color: #B45309 !important; }
        .ss-kpi-approved { background: #DCFCE7; color: #15803D !important; }
        .ss-kpi-rejected { background: #FEE2E2; color: #B91C1C !important; }

        .ss-panel-header {
            font-size: 1.05rem;
            font-weight: 700;
            color: #111827 !important;
            margin-bottom: 0.5rem;
        }
        .ss-queue-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            padding: 0.95rem 1.05rem;
            margin-bottom: 0.5rem;
        }
        .ss-queue-card-selected {
            background: #EFFBF6;
            border: 1.5px solid #0D5C4B;
        }
        .ss-card-top {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 0.75rem;
            margin-bottom: 0.65rem;
        }
        .ss-card-title {
            font-size: 0.96rem;
            font-weight: 700;
            color: #111827 !important;
        }
        .ss-card-meta {
            font-size: 0.8rem;
            color: #4B5563 !important;
            margin-top: 0.15rem;
        }
        .ss-card-amount-wrap {
            text-align: right;
            white-space: nowrap;
        }
        .ss-card-amount {
            font-size: 0.98rem;
            font-weight: 700;
            color: #111827 !important;
            margin-bottom: 0.2rem;
        }
        .ss-pill {
            display: inline-block;
            padding: 0.16rem 0.55rem;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
        }
        .ss-pill-pending { background: #FEF3C7; color: #B45309 !important; }
        .ss-pill-approved { background: #DCFCE7; color: #15803D !important; }
        .ss-pill-rejected { background: #FEE2E2; color: #B91C1C !important; }

        .ss-flag-row {
            display: flex;
            align-items: flex-start;
            gap: 0.55rem;
            margin-top: 0.42rem;
            font-size: 0.81rem;
            color: #374151 !important;
            line-height: 1.35;
        }
        .ss-flag-row span:last-child {
            color: #374151 !important;
        }
        .ss-flag-badge {
            display: inline-block;
            white-space: nowrap;
            padding: 0.15rem 0.5rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            flex-shrink: 0;
        }
        .ss-flag-policy { background: #FEF3C7; color: #B45309 !important; }
        .ss-flag-high { background: #FEE2E2; color: #B91C1C !important; }
        .ss-flag-dup { background: #DBEAFE; color: #1D4ED8 !important; }

        .ss-decision-id {
            font-size: 0.78rem;
            color: #4B5563 !important;
            font-weight: 600;
            margin-top: 0.25rem;
        }
        .ss-decision-name {
            font-size: 1.25rem;
            font-weight: 700;
            color: #111827 !important;
            margin: 0.1rem 0 0.2rem 0;
        }
        .ss-decision-sub {
            font-size: 0.86rem;
            color: #4B5563 !important;
            margin-bottom: 0.7rem;
        }
        .ss-decision-amount-row {
            display: flex;
            align-items: center;
            gap: 0.6rem;
            margin-bottom: 0.65rem;
        }
        .ss-decision-amount {
            font-size: 1.55rem;
            font-weight: 700;
            color: #111827 !important;
        }
        .ss-decision-flags {
            display: flex;
            flex-wrap: wrap;
            gap: 0.4rem;
            margin-bottom: 0.75rem;
        }
        div.stButton > button[kind="primary"],
        div.stButton > button[data-testid="stBaseButton-primary"] {
            background-color: #0D5C4B !important;
            border: 1px solid #0D5C4B !important;
            color: #FFFFFF !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }
        div.stButton > button[kind="primary"] *,
        div.stButton > button[data-testid="stBaseButton-primary"] * {
            color: #FFFFFF !important;
        }
        div.stButton > button[kind="primary"]:hover,
        div.stButton > button[data-testid="stBaseButton-primary"]:hover {
            background-color: #09473A !important;
            border-color: #09473A !important;
        }
        div.stButton > button[kind="secondary"],
        div.stButton > button[data-testid="stBaseButton-secondary"] {
            background-color: #FFFFFF !important;
            color: #111827 !important;
            border: 1px solid #D1D5DB !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }
        div.stButton > button[kind="secondary"] *,
        div.stButton > button[data-testid="stBaseButton-secondary"] * {
            color: #111827 !important;
        }
        div.stButton > button[kind="secondary"]:hover,
        div.stButton > button[data-testid="stBaseButton-secondary"]:hover {
            background-color: #F3F4F6 !important;
            border-color: #9CA3AF !important;
        }
        div.stButton > button:disabled {
            background-color: #E6F4F0 !important;
            color: #0D5C4B !important;
            border: 1px solid #A7F3D0 !important;
            opacity: 1 !important;
        }
        div.stButton > button:disabled * {
            color: #0D5C4B !important;
        }
        [class*="st-key-select_"] div.stButton > button[kind="secondary"]:not(:disabled),
        [class*="st-key-select_"] div.stButton > button[data-testid="stBaseButton-secondary"]:not(:disabled) {
            background-color: #E6F2EE !important;
            color: #0D5C4B !important;
            border: 1px solid #86BBAE !important;
        }
        [class*="st-key-select_"] div.stButton > button[kind="secondary"]:not(:disabled) *,
        [class*="st-key-select_"] div.stButton > button[data-testid="stBaseButton-secondary"]:not(:disabled) * {
            color: #0D5C4B !important;
        }
        [class*="st-key-select_"] div.stButton > button[kind="secondary"]:not(:disabled):hover,
        [class*="st-key-select_"] div.stButton > button[data-testid="stBaseButton-secondary"]:not(:disabled):hover {
            background-color: #0D5C4B !important;
            color: #FFFFFF !important;
            border-color: #0D5C4B !important;
        }
        [class*="st-key-select_"] div.stButton > button[kind="secondary"]:not(:disabled):hover *,
        [class*="st-key-select_"] div.stButton > button[data-testid="stBaseButton-secondary"]:not(:disabled):hover * {
            color: #FFFFFF !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_kpi_cards(summary: Dict[str, Any]) -> None:
    """Render the 3 top KPI summary cards (Pending, Approved, Rejected)."""
    k1, k2, k3 = st.columns(3, gap="medium")
    cards = [
        (k1, "PENDING", summary["pending_count"], "&#9719;", "ss-kpi-pending", "ss-kpi-card-pending"),
        (k2, "APPROVED", summary["approved_count"], "&#10003;", "ss-kpi-approved", "ss-kpi-card-approved"),
        (k3, "REJECTED", summary["rejected_count"], "&#10005;", "ss-kpi-rejected", "ss-kpi-card-rejected"),
    ]
    for col, label, value, icon_html, icon_cls, card_cls in cards:
        col.markdown(
            (
                f'<div class="ss-kpi-card {card_cls}">'
                f'<div><div class="ss-kpi-label">{label}</div>'
                f'<div class="ss-kpi-value">{value}</div></div>'
                f'<span class="ss-kpi-icon {icon_cls}">{icon_html}</span>'
                f"</div>"
            ),
            unsafe_allow_html=True,
        )


def _render_queue_card(item: Dict[str, Any], is_selected: bool) -> None:
    """Render a single flagged claim card inside the left queue."""
    claim = item["claim"]
    flags = item["flags"]
    review = item["review"]

    title = html.escape(f"{claim['employee_name']} · {claim['merchant']}")
    category_label = claim["category"] or "Uncategorised"
    meta = html.escape(
        f"{claim['claim_id']} · {_format_date(claim['claim_date'])} · {category_label}"
    )
    amount_text = f"₹{claim['amount_inr']:,}"
    status_html = _status_badge_html(review["status"])
    selected_cls = "ss-queue-card ss-queue-card-selected" if is_selected else "ss-queue-card"

    flags_html = "".join(
        f'<div class="ss-flag-row">{_flag_badge_html(f["rule_code"])}'
        f'<span>{html.escape(f["reason"])}</span></div>'
        for f in flags
    )

    st.markdown(
        f"""
        <div class="{selected_cls}">
            <div class="ss-card-top">
                <div>
                    <div class="ss-card-title">{title}</div>
                    <div class="ss-card-meta">{meta}</div>
                </div>
                <div class="ss-card-amount-wrap">
                    <div class="ss-card-amount">{amount_text}</div>
                    {status_html}
                </div>
            </div>
            {flags_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_policy_review_page() -> None:
    """Render Screen 4: Policy Review matching the SpendSense two-column layout."""
    try:
        st.set_page_config(page_title="SpendSense - Policy Review", layout="wide")
    except Exception:
        pass

    _inject_styles()

    ok_sum, summary, err_sum = get_policy_summary()
    ok_flags, flagged_claims, err_flags = get_policy_flags()
    ok_rules, rules, _ = get_policy_rules()

    if not ok_sum or not ok_flags:
        st.markdown('<h1 class="ss-page-title">Policy Review</h1>', unsafe_allow_html=True)
        st.error(err_sum or err_flags or "Failed to load Policy Review data.")
        st.info("Ensure the FastAPI server is running (`uvicorn app.main:app --reload --port 8000`).")
        return

    title_col, reset_all_col = st.columns([4, 1], vertical_alignment="center")
    with title_col:
        st.markdown('<h1 class="ss-page-title">Policy Review</h1>', unsafe_allow_html=True)
        st.markdown(
            f'<p class="ss-page-sub">{summary["total_flagged"]} flagged claims · '
            "decisions are saved in SQLite on this device</p>",
            unsafe_allow_html=True,
        )
    with reset_all_col:
        has_reviewed = (summary["approved_count"] + summary["rejected_count"]) > 0
        if st.button(
            "↺ Reset All",
            key="reset_all_btn",
            disabled=not has_reviewed,
            use_container_width=True,
        ):
            ok, _, msg = reset_all_claims()
            if ok:
                for key in list(st.session_state.keys()):
                    if key.startswith("comment_"):
                        st.session_state.pop(key, None)
            st.session_state["policy_flash"] = (ok, msg)
            st.rerun()

    _render_kpi_cards(summary)
    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    if "policy_status_tab" not in st.session_state:
        st.session_state["policy_status_tab"] = "Pending"

    left_col, right_col = st.columns([1.45, 1], gap="large")

    with left_col:
        with st.container(border=True):
            h_col, tab_col = st.columns([1, 1.8])
            h_col.markdown('<div class="ss-panel-header">Flagged queue</div>', unsafe_allow_html=True)
            tab_cols = tab_col.columns(4)
            active_tab = st.session_state["policy_status_tab"]
            for idx, tab_name in enumerate(STATUS_TABS):
                btn_type = "primary" if active_tab == tab_name else "secondary"
                if tab_cols[idx].button(
                    tab_name,
                    key=f"tab_{tab_name}",
                    type=btn_type,
                    use_container_width=True,
                ):
                    st.session_state["policy_status_tab"] = tab_name
                    st.rerun()

            filtered: List[Dict[str, Any]] = [
                item
                for item in flagged_claims
                if active_tab == "All" or item["review"]["status"] == active_tab
            ]

            if not filtered:
                st.session_state["selected_claim_id"] = None
                st.info(f"No {active_tab.lower()} flagged claims right now.")
            else:
                selected_id: Optional[str] = st.session_state.get("selected_claim_id")
                filtered_ids = {item["claim"]["claim_id"] for item in filtered}
                if selected_id not in filtered_ids:
                    selected_id = filtered[0]["claim"]["claim_id"]
                    st.session_state["selected_claim_id"] = selected_id

                for item in filtered:
                    cid = item["claim"]["claim_id"]
                    is_selected = cid == selected_id
                    _render_queue_card(item, is_selected=is_selected)
                    btn_label = "Selected for review" if is_selected else f"Review {cid}"
                    if st.button(
                        btn_label,
                        key=f"select_{cid}",
                        disabled=is_selected,
                        use_container_width=True,
                    ):
                        st.session_state["selected_claim_id"] = cid
                        st.rerun()

    with right_col:
        if "policy_flash" in st.session_state:
            ok, msg = st.session_state.pop("policy_flash")
            cls = "ss-flash-ok" if ok else "ss-flash-err"
            prefix = "✓" if ok else "✕"
            st.markdown(
                f'<div class="{cls}">{prefix} {html.escape(str(msg))}</div>',
                unsafe_allow_html=True,
            )

        with st.container(border=True):
            st.markdown('<div class="ss-panel-header">Decision</div>', unsafe_allow_html=True)

            selected_id = st.session_state.get("selected_claim_id")
            selected_item = next(
                (item for item in filtered if item["claim"]["claim_id"] == selected_id),
                filtered[0] if filtered else None,
            )

            if not selected_item:
                st.info("Select a flagged claim from the queue to review it.")
            else:
                claim = selected_item["claim"]
                flags = selected_item["flags"]
                review = selected_item["review"]
                cid = claim["claim_id"]

                badges_html = "".join(_flag_badge_html(f["rule_code"]) for f in flags)
                st.markdown(
                    f"""
                    <div class="ss-decision-id">{html.escape(cid)}</div>
                    <div class="ss-decision-name">{html.escape(claim["employee_name"])}</div>
                    <div class="ss-decision-sub">
                        {html.escape(claim["department"])} · {html.escape(claim["description"] or claim["merchant"])}
                    </div>
                    <div class="ss-decision-amount-row">
                        <span class="ss-decision-amount">₹{claim["amount_inr"]:,}</span>
                        {_status_badge_html(review["status"])}
                    </div>
                    <div class="ss-decision-flags">{badges_html}</div>
                    """,
                    unsafe_allow_html=True,
                )

                for flag in flags:
                    st.markdown(
                        f'<div class="ss-decision-reason">&bull; {html.escape(flag["reason"])}</div>',
                        unsafe_allow_html=True,
                    )

                if review.get("updated_at"):
                    st.caption(f"Last updated: {review['updated_at']}")

                is_pending = review["status"] == "Pending"
                if is_pending:
                    comment_val = st.text_area(
                        "Reviewer comment",
                        value=review.get("comment", ""),
                        key=f"comment_{cid}",
                        placeholder="e.g. Approved as client summit was pre-approved by VP Sales",
                        height=105,
                    )

                    b_reject, b_approve = st.columns(2, gap="small")
                    if b_reject.button("✕ Reject", key=f"reject_{cid}", use_container_width=True):
                        ok, _, msg = reject_claim(cid, comment_val)
                        st.session_state["policy_flash"] = (ok, msg)
                        st.rerun()

                    if b_approve.button(
                        "✓ Approve",
                        key=f"approve_{cid}",
                        type="primary",
                        use_container_width=True,
                    ):
                        ok, _, msg = approve_claim(cid, comment_val)
                        st.session_state["policy_flash"] = (ok, msg)
                        st.rerun()
                else:
                    saved_comment = review.get("comment") or "No comment provided."
                    st.markdown(
                        f"""
                        <div class="ss-queue-card" style="margin-top: 0.5rem;">
                            <div class="ss-kpi-label" style="margin-bottom: 0.25rem;">
                                Decision Recorded ({html.escape(review["status"])})
                            </div>
                            <div class="ss-decision-reason" style="margin: 0;">
                                {html.escape(saved_comment)}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        "↺ Reset to Pending",
                        key=f"reset_{cid}",
                        use_container_width=True,
                    ):
                        ok, _, msg = reset_claim(cid)
                        if ok:
                            st.session_state.pop(f"comment_{cid}", None)
                        st.session_state["policy_flash"] = (ok, msg)
                        st.rerun()

        if ok_rules and rules:
            with st.expander("Active Policy Rules (expense_policy.csv)", expanded=False):
                for rule in rules:
                    limit_text = f" — Limit: ₹{rule['limit_inr']:,}" if rule.get("limit_inr") else ""
                    st.write(f"- **{rule['category']}**: {rule['rule']}{limit_text}")


if __name__ == "__main__":
    render_policy_review_page()
