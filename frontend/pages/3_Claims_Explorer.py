"""Screen 3: Claims Explorer — SpendSense Finance Reviewer UI."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Dict, List

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from frontend.utils.claims_helper import (  # noqa: E402
    apply_explorer_query,
    claims_to_csv_bytes,
    escape_html,
    format_display_date,
    format_inr,
    get_filter_options,
    load_claims_data,
)

# Guard page config when launched inside Anjan's unified frontend/app.py multipage shell
if not st.session_state.get("spendsense_configured"):
    st.set_page_config(
        page_title="Claims Explorer · SpendSense",
        page_icon="🔎",
        layout="wide",
    )

PAGE_SIZE = 15

FLAG_DROPDOWN_MAP = {
    "All flags": "All",
    "Flagged only": "Flagged Only",
    "Duplicates only": "Duplicates Only",
    "Policy violations only": "Policy Limit Breaches Only",
    "Clean only": "Clean Only",
}

SORTABLE_HEADERS = [
    ("claim_id", "Claim ID"),
    ("employee_name", "Employee"),
    ("department", "Department"),
    ("claim_date", "Date"),
]


def _inject_spendsense_css() -> None:
    """Apply the SpendSense theme (dark teal sidebar, warm cream canvas, rounded white cards, pills)."""
    st.markdown(
        """
        <style>
        /* Main canvas */
        .stApp {
            background-color: #FAF9F6;
            color: #0F172A;
        }
        [data-testid="stHeader"] {
            background-color: #FAF9F6;
        }
        .block-container {
            padding-top: 3rem;
            padding-bottom: 2.5rem;
            max-width: 1380px;
        }

        /* High-contrast light surfaces for buttons, inputs, and dropdowns (prevents dark-theme black-on-black) */
        [data-testid="stMain"] .stButton > button,
        [data-testid="stMain"] .stDownloadButton > button {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
            white-space: nowrap !important;
            padding: 0.42rem 0.75rem !important;
            min-height: 2.35rem !important;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
            transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
        }
        [data-testid="stMain"] .stButton > button *,
        [data-testid="stMain"] .stDownloadButton > button * {
            color: inherit !important;
        }
        [data-testid="stMain"] .stButton > button:hover,
        [data-testid="stMain"] .stDownloadButton > button:hover {
            background-color: #F0FDFA !important;
            border-color: #0D9488 !important;
            color: #0F766E !important;
        }
        [data-testid="stMain"] .stButton > button:disabled {
            background-color: #F8FAFC !important;
            color: #94A3B8 !important;
            border-color: #E2E8F0 !important;
            opacity: 1 !important;
        }
        [data-testid="stMain"] [data-baseweb="input"] > div,
        [data-testid="stMain"] [data-baseweb="select"] > div {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
        }
        [data-testid="stMain"] [data-baseweb="input"] input,
        [data-testid="stMain"] [data-baseweb="select"] span,
        [data-testid="stMain"] [data-baseweb="select"] div {
            color: #0F172A !important;
            -webkit-text-fill-color: #0F172A !important;
        }
        [data-testid="stMain"] [data-baseweb="input"] input::placeholder {
            color: #64748B !important;
            -webkit-text-fill-color: #64748B !important;
            opacity: 1 !important;
        }
        [data-testid="stMain"] [data-baseweb="select"] svg {
            fill: #475569 !important;
        }
        [data-baseweb="popover"],
        [data-baseweb="popover"] ul,
        [data-baseweb="popover"] [role="listbox"],
        [data-baseweb="popover"] [role="option"] {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
        }
        [data-baseweb="popover"] [role="option"]:hover,
        [data-baseweb="popover"] [aria-selected="true"] {
            background-color: #F0FDFA !important;
            color: #0F766E !important;
        }

        /* Crisp white rounded cards for bordered containers */
        [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF !important;
            border: 1px solid #E6E8E4 !important;
            border-radius: 14px !important;
            padding: 12px 16px !important;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03) !important;
        }

        /* Sidebar matching SpendSense dark teal */
        [data-testid="stSidebar"] {
            background-color: #0D2426;
            border-right: 1px solid #133437;
        }
        [data-testid="stSidebar"] * {
            color: #E2E8F0;
        }
        [data-testid="stSidebarNav"] a {
            border-radius: 10px;
            margin: 2px 8px;
            padding: 6px 10px;
        }
        [data-testid="stSidebarNav"] a[aria-current="page"] {
            background-color: #133437;
            color: #5EEAD4 !important;
            font-weight: 600;
        }

        /* Brand & footer blocks inside sidebar */
        .ss-brand {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 6px 4px 14px 4px;
            border-bottom: 1px solid #1A3A3D;
            margin-bottom: 12px;
        }
        .ss-brand-icon {
            width: 36px;
            height: 36px;
            border-radius: 10px;
            background: linear-gradient(135deg, #2DD4BF, #14B8A6);
            color: #06282A !important;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 800;
            font-size: 18px;
        }
        .ss-brand-title {
            font-size: 16px;
            font-weight: 700;
            color: #FFFFFF !important;
            line-height: 1.2;
        }
        .ss-brand-sub {
            font-size: 11px;
            color: #94A3B8 !important;
        }
        .ss-sidebar-footer {
            margin-top: 24px;
            padding: 12px;
            border-radius: 10px;
            background-color: #112D30;
            border: 1px solid #1C4448;
            font-size: 12px;
        }

        /* Page heading */
        .ss-page-title {
            font-size: 28px;
            font-weight: 700;
            color: #0F172A;
            margin: 0;
            letter-spacing: -0.02em;
        }
        .ss-page-sub {
            font-size: 14px;
            color: #64748B;
            margin-top: 2px;
            margin-bottom: 14px;
        }

        /* White rounded card wrapper */
        .ss-card {
            background-color: #FFFFFF;
            border: 1px solid #E6E8E4;
            border-radius: 14px;
            padding: 16px 18px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
            margin-bottom: 14px;
        }

        /* Table cell typography */
        .ss-cell-main {
            font-size: 13.5px;
            font-weight: 600;
            color: #0F172A;
            line-height: 1.3;
        }
        .ss-cell-sub {
            font-size: 11.5px;
            color: #64748B;
            line-height: 1.3;
        }
        .ss-cell-plain {
            font-size: 13.5px;
            color: #1E293B;
            padding-top: 4px;
        }
        .ss-cell-amount {
            font-size: 13.5px;
            font-weight: 700;
            color: #0F172A;
            text-align: right;
            padding-top: 4px;
            font-variant-numeric: tabular-nums;
        }
        .ss-uncat {
            font-size: 13px;
            font-weight: 600;
            color: #B45309;
        }

        /* Status & flag pills */
        .ss-pill {
            display: inline-flex;
            align-items: center;
            gap: 5px;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 600;
            line-height: 1.35;
            white-space: nowrap;
            margin: 2px 4px 2px 0;
        }
        .ss-status-pending { background: #FEF3C7; color: #B45309; }
        .ss-status-approved { background: #DCFCE7; color: #15803D; }
        .ss-status-rejected { background: #FEE2E2; color: #B91C1C; }

        .ss-flag-policy { background: #FEF3C7; color: #92400E; border: 1px solid #FDE68A; }
        .ss-flag-duplicate { background: #DBEAFE; color: #1D4ED8; border: 1px solid #BFDBFE; }
        .ss-flag-high { background: #FFE4E6; color: #BE123C; border: 1px solid #FECDD3; }

        .ss-row-divider {
            border-top: 1px solid #F1F5F9;
            margin: 6px 0;
        }

        /* Detail card */
        .ss-detail-header {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 16px;
            padding-bottom: 12px;
            border-bottom: 1px solid #E2E8F0;
            margin-bottom: 12px;
        }
        .ss-detail-amount {
            font-size: 24px;
            font-weight: 800;
            color: #0F172A;
            font-variant-numeric: tabular-nums;
        }
        .ss-flag-box {
            border-radius: 10px;
            padding: 10px 14px;
            margin-bottom: 8px;
            font-size: 13px;
        }
        .ss-flag-box-high {
            background: #FFF1F2;
            border: 1px solid #FECDD3;
            color: #9F1239;
        }
        .ss-flag-box-medium {
            background: #FFFBEB;
            border: 1px solid #FDE68A;
            color: #92400E;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _init_session_state() -> None:
    defaults = {
        "ce_search": "",
        "ce_category": "All categories",
        "ce_department": "All departments",
        "ce_status": "All statuses",
        "ce_flag": "All flags",
        "ce_month": "All months",
        "ce_sort_by": "claim_date",
        "ce_sort_desc": True,
        "ce_page": 1,
        "ce_selected_claim_id": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _reset_filters() -> None:
    st.session_state["ce_search"] = ""
    st.session_state["ce_category"] = "All categories"
    st.session_state["ce_department"] = "All departments"
    st.session_state["ce_status"] = "All statuses"
    st.session_state["ce_flag"] = "All flags"
    st.session_state["ce_month"] = "All months"
    st.session_state["ce_page"] = 1


def _toggle_sort(col_key: str) -> None:
    if st.session_state["ce_sort_by"] == col_key:
        st.session_state["ce_sort_desc"] = not st.session_state["ce_sort_desc"]
    else:
        st.session_state["ce_sort_by"] = col_key
        st.session_state["ce_sort_desc"] = col_key in ("claim_date", "amount_inr")
    st.session_state["ce_page"] = 1


def _sort_arrow(col_key: str) -> str:
    if st.session_state["ce_sort_by"] != col_key:
        return "⇅"
    return "↓" if st.session_state["ce_sort_desc"] else "↑"


def _load_live_claims() -> tuple[List[Dict[str, Any]], str]:
    """Load fresh claims on every render so Policy Review & AI category changes appear immediately."""
    return load_claims_data()


def _status_pill_html(status: str) -> str:
    normalized = (status or "Pending").strip()
    css_cls = {
        "Pending": "ss-status-pending",
        "Approved": "ss-status-approved",
        "Rejected": "ss-status-rejected",
    }.get(normalized, "ss-status-pending")
    return f'<span class="ss-pill {css_cls}">● {escape_html(normalized)}</span>'


def _flags_pills_html(flags: List[Dict[str, Any]]) -> str:
    if not flags:
        return ""
    pills: List[str] = []
    for flag in flags:
        code = str(flag.get("code") or flag.get("rule_code") or "").upper()
        if code in ("DUPLICATE_CLAIM", "DUPLICATE"):
            pills.append('<span class="ss-pill ss-flag-duplicate">⧉ Duplicate</span>')
        elif code in ("HIGH_VALUE_FINANCE_REVIEW", "FINANCE_REVIEW"):
            pills.append('<span class="ss-pill ss-flag-high">◆ High Value</span>')
        else:
            pills.append('<span class="ss-pill ss-flag-policy">⚠ Policy Violation</span>')
    return "".join(pills)


def _render_sidebar_chrome(total_claims: int, flagged_pending: int, data_source: str) -> None:
    with st.sidebar:
        st.markdown(
            f"""
            <div class="ss-brand">
                <div class="ss-brand-icon">₹</div>
                <div>
                    <div class="ss-brand-title">SpendSense</div>
                    <div class="ss-brand-sub">Expense Claim Analyser</div>
                </div>
            </div>
            <div style="font-size:12px; color:#94A3B8; padding: 0 4px 8px 4px;">
                Flagged pending review: <strong style="color:#5EEAD4;">{flagged_pending}</strong>
            </div>
            <div class="ss-sidebar-footer">
                <div style="color:#94A3B8; font-size:11px;">Active dataset</div>
                <div style="color:#FFFFFF; font-weight:700; margin:2px 0;">{escape_html(data_source)}</div>
                <div style="color:#94A3B8; font-size:11px;">{total_claims} claims · Finance Reviewer</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link("pages/1_Upload_Overview.py", label="Overview")
        st.page_link("pages/2_Spend_Dashboard.py", label="Spend Dashboard")
        st.page_link("pages/3_Claims_Explorer.py", label="Claims Explorer")
        st.page_link("pages/4_Policy_Review.py", label="Policy Review")


def _render_claim_detail_card(
    claim: Dict[str, Any],
    all_claims_by_id: Dict[str, Dict[str, Any]],
) -> None:
    """Render detailed claim inspection card styled like the SpendSense Decision/Detail card."""
    flags = claim.get("flags") or []
    status = claim.get("review_status") or "Pending"
    cat_html = (
        escape_html(claim["category"])
        if claim.get("category")
        else '<span class="ss-uncat">Uncategorised (Pending AI)</span>'
    )
    if claim.get("ai_categorised"):
        cat_html += ' <span class="ss-pill ss-flag-duplicate">AI Suggested</span>'

    with st.container(border=True):
        head_left, head_right = st.columns([5, 1])
        with head_left:
            st.markdown(
                f"""
                <div class="ss-detail-header">
                    <div>
                        <div class="ss-cell-sub">{escape_html(claim['claim_id'])} · {escape_html(format_display_date(claim['claim_date']))}</div>
                        <div style="font-size:20px; font-weight:700; color:#0F172A;">{escape_html(claim['employee_name'])} <span class="ss-cell-sub">({escape_html(claim['employee_id'])})</span></div>
                        <div class="ss-cell-sub">{escape_html(claim['department'])} · {escape_html(claim['description'])}</div>
                    </div>
                    <div style="text-align:right;">
                        <div class="ss-detail-amount">{escape_html(format_inr(claim['amount_inr']))}</div>
                        <div style="margin-top:4px;">{_status_pill_html(status)} {_flags_pills_html(flags)}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with head_right:
            if st.button("✕ Close", key="close_detail_btn", width="stretch"):
                st.session_state["ce_selected_claim_id"] = None
                st.rerun()

        m1, m2, m3 = st.columns(3)
        with m1:
            st.markdown(f"<div class='ss-cell-sub'>Category</div><div class='ss-cell-main'>{cat_html}</div>", unsafe_allow_html=True)
        with m2:
            st.markdown(
                f"<div class='ss-cell-sub'>Merchant</div><div class='ss-cell-main'>{escape_html(claim['merchant'])}</div>",
                unsafe_allow_html=True,
            )
        with m3:
            st.markdown(
                f"<div class='ss-cell-sub'>Payment Mode</div><div class='ss-cell-main'>{escape_html(claim['payment_mode'])}</div>",
                unsafe_allow_html=True,
            )

        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
        st.markdown("**Policy & Duplicate Flags**")
        if not flags:
            st.success("No policy violations or duplicate flags detected for this claim.")
        else:
            for flag in flags:
                severity = str(flag.get("severity", "medium")).lower()
                box_cls = "ss-flag-box-high" if severity == "high" else "ss-flag-box-medium"
                code = flag.get("code") or flag.get("rule_code") or "FLAG"
                reason = flag.get("reason", "")
                st.markdown(
                    f'<div class="ss-flag-box {box_cls}"><strong>{escape_html(code)}</strong> — {escape_html(reason)}</div>',
                    unsafe_allow_html=True,
                )

            dup_ids = claim.get("duplicate_of") or []
            if dup_ids:
                st.markdown("**Matching Duplicate Claim(s)**")
                for dup_id in dup_ids:
                    match = all_claims_by_id.get(dup_id)
                    if match:
                        st.info(
                            f"**{match['claim_id']}** · {match['employee_name']} ({match['employee_id']}) · "
                            f"{format_display_date(match['claim_date'])} · {match['merchant']} · "
                            f"{format_inr(match['amount_inr'])} · Status: **{match.get('review_status', 'Pending')}**"
                        )

        comment = claim.get("review_comment") or ""
        st.markdown("**Reviewer Comment**")
        if status == "Approved":
            st.success(comment or "Approved by Finance Reviewer.")
        elif status == "Rejected":
            st.error(comment or "Rejected by Finance Reviewer.")
        else:
            st.caption(comment or "Pending Finance Review — open **Policy Review** to approve or reject.")


def main() -> None:
    _init_session_state()
    _inject_spendsense_css()

    all_claims, data_source = _load_live_claims()
    if not all_claims:
        st.error("No expense claims found. Upload `expense_claims.csv` on the Upload & Overview page.")
        return

    flagged_pending = sum(
        1 for c in all_claims if c.get("is_flagged") and (c.get("review_status") or "Pending") == "Pending"
    )
    _render_sidebar_chrome(len(all_claims), flagged_pending, data_source)
    _render_live_claims()


@st.fragment(run_every="5s")
def _render_live_claims() -> None:
    """Refresh claim statuses periodically without rerendering sidebar elements."""
    all_claims, _ = _load_live_claims()
    if not all_claims:
        st.error("No expense claims found. Upload `expense_claims.csv` on the Upload & Overview page.")
        return

    options = get_filter_options(all_claims)

    # Top Title Row (single-level columns so buttons never clip)
    hdr_l, hdr_refresh, hdr_reset = st.columns([4.4, 1.05, 0.95], vertical_alignment="center")
    with hdr_l:
        st.markdown('<h1 class="ss-page-title">Claims Explorer</h1>', unsafe_allow_html=True)
    with hdr_refresh:
        if st.button("🔄 Refresh", width="stretch"):
            st.rerun()
    with hdr_reset:
        if st.button("Reset", on_click=_reset_filters, width="stretch"):
            st.rerun()

    # Filter Bar matching Image 1
    c_search, c_cat, c_dept, c_stat, c_flag = st.columns([2.2, 1.3, 1.3, 1.2, 1.3])
    with c_search:
        st.text_input(
            "Search",
            key="ce_search",
            label_visibility="collapsed",
            placeholder="🔍 Search employee, merchant, claim ID...",
        )
    with c_cat:
        st.selectbox(
            "Category",
            options=["All categories"] + options["categories"],
            key="ce_category",
            label_visibility="collapsed",
        )
    with c_dept:
        st.selectbox(
            "Department",
            options=["All departments"] + options["departments"],
            key="ce_department",
            label_visibility="collapsed",
        )
    with c_stat:
        st.selectbox(
            "Status",
            options=["All statuses"] + options["review_statuses"],
            key="ce_status",
            label_visibility="collapsed",
        )
    with c_flag:
        st.selectbox(
            "Flags",
            options=list(FLAG_DROPDOWN_MAP.keys()),
            key="ce_flag",
            label_visibility="collapsed",
        )

    # Query claims
    filtered_claims = apply_explorer_query(
        all_claims,
        search=st.session_state["ce_search"],
        departments=None if st.session_state["ce_department"] == "All departments" else [st.session_state["ce_department"]],
        categories=None if st.session_state["ce_category"] == "All categories" else [st.session_state["ce_category"]],
        months=None if st.session_state["ce_month"] == "All months" else [st.session_state["ce_month"]],
        flag_filter=FLAG_DROPDOWN_MAP[st.session_state["ce_flag"]],
        review_statuses=None if st.session_state["ce_status"] == "All statuses" else [st.session_state["ce_status"]],
        sort_by=st.session_state["ce_sort_by"],
        descending=st.session_state["ce_sort_desc"],
    )

    sub_l, sub_m, sub_r = st.columns([2.5, 1.2, 1.1])
    with sub_l:
        flagged_in_view = sum(1 for c in filtered_claims if c.get("is_flagged"))
        spend_in_view = sum(int(c["amount_inr"]) for c in filtered_claims)
        st.markdown(
            f'<div class="ss-page-sub">{len(filtered_claims)} of {len(all_claims)} claims · '
            f'{format_inr(spend_in_view)} · {flagged_in_view} flagged</div>',
            unsafe_allow_html=True,
        )
    with sub_m:
        st.selectbox(
            "Month",
            options=["All months"] + options["months"],
            key="ce_month",
            label_visibility="collapsed",
        )
    with sub_r:
        st.download_button(
            "⬇ Export CSV",
            data=claims_to_csv_bytes(filtered_claims),
            file_name="spendsense_claims_filtered.csv",
            mime="text/csv",
            width="stretch",
        )

    if not filtered_claims:
        st.info("No claims match your current filters. Click **Reset** to show all claims.")
        return

    # Pagination
    total_pages = max(1, math.ceil(len(filtered_claims) / PAGE_SIZE))
    if st.session_state["ce_page"] > total_pages:
        st.session_state["ce_page"] = 1
    page = st.session_state["ce_page"]
    start_idx = (page - 1) * PAGE_SIZE
    page_claims = filtered_claims[start_idx : start_idx + PAGE_SIZE]

    # Claims Table Card
    with st.container(border=True):
        col_widths = [1.05, 1.55, 1.15, 1.15, 1.75, 0.95, 1.15, 1.65]
        h_cols = st.columns(col_widths)
        for idx, (col_key, col_label) in enumerate(SORTABLE_HEADERS):
            with h_cols[idx]:
                if st.button(f"{col_label} {_sort_arrow(col_key)}", key=f"sort_{col_key}", width="stretch"):
                    _toggle_sort(col_key)
                    st.rerun()
        with h_cols[4]:
            st.markdown("<div class='ss-cell-sub' style='padding-top:8px; font-weight:600;'>Category / Merchant</div>", unsafe_allow_html=True)
        with h_cols[5]:
            if st.button(f"Amount {_sort_arrow('amount_inr')}", key="sort_amount_inr", width="stretch"):
                _toggle_sort("amount_inr")
                st.rerun()
        with h_cols[6]:
            st.markdown("<div class='ss-cell-sub' style='padding-top:8px; font-weight:600;'>Status</div>", unsafe_allow_html=True)
        with h_cols[7]:
            st.markdown("<div class='ss-cell-sub' style='padding-top:8px; font-weight:600;'>Flags</div>", unsafe_allow_html=True)

        for claim in page_claims:
            st.markdown('<div class="ss-row-divider"></div>', unsafe_allow_html=True)
            r_cols = st.columns(col_widths)
            is_selected = st.session_state["ce_selected_claim_id"] == claim["claim_id"]

            with r_cols[0]:
                btn_label = f"▸ {claim['claim_id']}" if is_selected else claim["claim_id"]
                if st.button(btn_label, key=f"row_{claim['claim_id']}", width="stretch"):
                    st.session_state["ce_selected_claim_id"] = claim["claim_id"]
                    st.rerun()
            with r_cols[1]:
                st.markdown(
                    f"<div class='ss-cell-main'>{escape_html(claim['employee_name'])}</div>"
                    f"<div class='ss-cell-sub'>{escape_html(claim['employee_id'])}</div>",
                    unsafe_allow_html=True,
                )
            with r_cols[2]:
                st.markdown(f"<div class='ss-cell-plain'>{escape_html(claim['department'])}</div>", unsafe_allow_html=True)
            with r_cols[3]:
                st.markdown(
                    f"<div class='ss-cell-plain'>{escape_html(format_display_date(claim['claim_date']))}</div>",
                    unsafe_allow_html=True,
                )
            with r_cols[4]:
                cat_markup = (
                    f"<div class='ss-cell-main'>{escape_html(claim['category'])}</div>"
                    if claim.get("category")
                    else "<div class='ss-uncat'>Uncategorised</div>"
                )
                st.markdown(
                    f"{cat_markup}<div class='ss-cell-sub'>{escape_html(claim['merchant'])}</div>",
                    unsafe_allow_html=True,
                )
            with r_cols[5]:
                st.markdown(
                    f"<div class='ss-cell-amount'>{escape_html(format_inr(claim['amount_inr']))}</div>",
                    unsafe_allow_html=True,
                )
            with r_cols[6]:
                st.markdown(_status_pill_html(claim.get("review_status") or "Pending"), unsafe_allow_html=True)
            with r_cols[7]:
                st.markdown(_flags_pills_html(claim.get("flags") or []), unsafe_allow_html=True)

    # Pagination Footer
    p1, p2, p3 = st.columns([1, 2, 1])
    with p1:
        if st.button("← Previous", disabled=(page <= 1), width="stretch"):
            st.session_state["ce_page"] = page - 1
            st.rerun()
    with p2:
        st.markdown(
            f"<div style='text-align:center; color:#64748B; font-size:13px; padding-top:8px;'>"
            f"Showing {start_idx + 1}–{min(start_idx + PAGE_SIZE, len(filtered_claims))} of {len(filtered_claims)} · "
            f"Page {page} of {total_pages}</div>",
            unsafe_allow_html=True,
        )
    with p3:
        if st.button("Next →", disabled=(page >= total_pages), width="stretch"):
            st.session_state["ce_page"] = page + 1
            st.rerun()

    # Selected Claim Detail Inspector
    all_claims_by_id = {c["claim_id"]: c for c in all_claims}
    selected_id = st.session_state.get("ce_selected_claim_id")
    if selected_id and selected_id in all_claims_by_id:
        _render_claim_detail_card(all_claims_by_id[selected_id], all_claims_by_id)
    else:
        st.caption("Tip: Click any **Claim ID** in the table above to inspect full claim details, policy limits, and duplicate matches.")


if __name__ == "__main__":
    main()
