"""Screen 3: Claims Explorer — searchable, sortable, filterable claims table with detail & flag inspection."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from frontend.utils.claims_helper import (  # noqa: E402
    apply_explorer_query,
    claims_to_csv_bytes,
    format_inr,
    get_filter_options,
    load_claims_data,
)

st.set_page_config(
    page_title="Claims Explorer · SpendSense",
    page_icon="🔎",
    layout="wide",
)

SORT_OPTIONS: Dict[str, tuple[str, bool]] = {
    "Date (Newest first)": ("claim_date", True),
    "Date (Oldest first)": ("claim_date", False),
    "Amount (Highest first)": ("amount_inr", True),
    "Amount (Lowest first)": ("amount_inr", False),
    "Flags (Most first)": ("flag_count", True),
    "Employee Name (A → Z)": ("employee_name", False),
    "Department (A → Z)": ("department", False),
    "Claim ID (A → Z)": ("claim_id", False),
}

FLAG_FILTER_OPTIONS = [
    "All",
    "Flagged Only",
    "Duplicates Only",
    "Policy Limit Breaches Only",
    "Clean Only",
]


def _init_session_state() -> None:
    defaults = {
        "explorer_search": "",
        "explorer_depts": [],
        "explorer_cats": [],
        "explorer_months": [],
        "explorer_modes": [],
        "explorer_flag_filter": "All",
        "explorer_statuses": [],
        "explorer_sort_label": "Date (Newest first)",
        "explorer_selected_claim_id": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _reset_filters() -> None:
    st.session_state["explorer_search"] = ""
    st.session_state["explorer_depts"] = []
    st.session_state["explorer_cats"] = []
    st.session_state["explorer_months"] = []
    st.session_state["explorer_modes"] = []
    st.session_state["explorer_flag_filter"] = "All"
    st.session_state["explorer_statuses"] = []
    st.session_state["explorer_sort_label"] = "Date (Newest first)"


@st.cache_data(ttl=15, show_spinner=False)
def _cached_load_claims() -> tuple[List[Dict[str, Any]], str]:
    return load_claims_data()


def _flag_summary_badge(claim: Dict[str, Any]) -> str:
    flags = claim.get("flags") or []
    if not flags:
        return "Clean"
    labels: List[str] = []
    if claim.get("is_duplicate"):
        labels.append("Duplicate")
    non_dup = [f for f in flags if f.get("code") != "DUPLICATE_CLAIM"]
    if non_dup:
        labels.append(f"{len(non_dup)} Policy")
    return f"{len(flags)} Flag(s): " + " + ".join(labels)


def _render_claim_detail(claim: Dict[str, Any], all_claims_by_id: Dict[str, Dict[str, Any]]) -> None:
    """Render the selected claim's full metadata, policy flags, duplicates, and review status."""
    st.subheader(f"Claim Detail — {claim['claim_id']}")

    top_left, top_right = st.columns([2, 1])
    with top_left:
        st.markdown(f"**{claim['employee_name']}** (`{claim['employee_id']}`) · {claim['department']}")
        st.caption(f"Submitted on **{claim['claim_date']}** via **{claim['payment_mode']}**")
    with top_right:
        st.metric("Claim Amount", format_inr(claim["amount_inr"]))

    c1, c2, c3 = st.columns(3)
    with c1:
        cat_label = claim["category"] if claim.get("category") else "Uncategorised (Needs AI)"
        if claim.get("ai_categorised"):
            cat_label = f"{cat_label} (AI)"
        st.text_input("Category", value=cat_label, disabled=True, key=f"det_cat_{claim['claim_id']}")
    with c2:
        st.text_input("Merchant", value=claim["merchant"], disabled=True, key=f"det_merch_{claim['claim_id']}")
    with c3:
        st.text_input(
            "Review Status",
            value=claim.get("review_status") or "Pending",
            disabled=True,
            key=f"det_status_{claim['claim_id']}",
        )

    st.text_area(
        "Description",
        value=claim["description"],
        height=70,
        disabled=True,
        key=f"det_desc_{claim['claim_id']}",
    )

    st.markdown("#### Policy & Duplicate Flags")
    flags = claim.get("flags") or []
    if not flags:
        st.success("No policy violations or duplicate flags detected for this claim.")
    else:
        for idx, flag in enumerate(flags, start=1):
            severity = str(flag.get("severity", "medium")).upper()
            code = flag.get("code", "FLAG")
            reason = flag.get("reason", "")
            if severity == "HIGH":
                st.error(f"**Flag {idx} [{code}]** — {reason}")
            else:
                st.warning(f"**Flag {idx} [{code}]** — {reason}")

        dup_ids = claim.get("duplicate_of") or []
        if dup_ids:
            with st.expander("Inspect Matching Duplicate Claim(s)", expanded=True):
                for dup_id in dup_ids:
                    match = all_claims_by_id.get(dup_id)
                    if match:
                        st.markdown(
                            f"- **`{match['claim_id']}`**: {match['employee_name']} (`{match['employee_id']}`) · "
                            f"{match['claim_date']} · {match['merchant']} · {format_inr(match['amount_inr'])} "
                            f"(Status: **{match.get('review_status', 'Pending')}**)"
                        )
                    else:
                        st.markdown(f"- **`{dup_id}`**")

    st.markdown("#### Reviewer Decision")
    status = claim.get("review_status") or "Pending"
    comment = claim.get("review_comment") or ""
    if status == "Approved":
        st.success(f"**Approved** — {comment or 'No reviewer comment recorded.'}")
    elif status == "Rejected":
        st.error(f"**Rejected** — {comment or 'No reviewer comment recorded.'}")
    else:
        st.info("**Pending Finance Review** — Open the **Policy Review** page to approve or reject this claim.")


def main() -> None:
    _init_session_state()

    header_col, action_col = st.columns([4, 1])
    with header_col:
        st.title("🔎 Claims Explorer")
        st.caption("Search, filter, sort, and inspect every expense claim alongside policy and duplicate flags.")
    with action_col:
        st.write("")
        if st.button("🔄 Refresh Data", width="stretch"):
            _cached_load_claims.clear()
            st.rerun()

    all_claims, data_source = _cached_load_claims()
    if not all_claims:
        st.error("No expense claims found. Upload `expense_claims.csv` on the Upload & Overview page.")
        return

    st.caption(f"Data source: `{data_source}` · Loaded **{len(all_claims)}** claims")

    options = get_filter_options(all_claims)

    # Search & Quick Actions Bar
    search_col, flag_col, sort_col, reset_col = st.columns([2.4, 1.4, 1.4, 0.8])
    with search_col:
        st.text_input(
            "Search Claims",
            key="explorer_search",
            placeholder="Search employee name/ID, merchant, claim ID, or description...",
        )
    with flag_col:
        st.selectbox("Flag Filter", options=FLAG_FILTER_OPTIONS, key="explorer_flag_filter")
    with sort_col:
        st.selectbox("Sort By", options=list(SORT_OPTIONS.keys()), key="explorer_sort_label")
    with reset_col:
        st.write("")
        st.write("")
        st.button("Clear", on_click=_reset_filters, width="stretch")

    with st.expander("More Filters (Department, Category, Month, Payment Mode, Review Status)", expanded=True):
        f1, f2, f3, f4, f5 = st.columns(5)
        with f1:
            st.multiselect("Department", options=options["departments"], key="explorer_depts")
        with f2:
            st.multiselect("Category", options=options["categories"], key="explorer_cats")
        with f3:
            st.multiselect("Month", options=options["months"], key="explorer_months")
        with f4:
            st.multiselect("Payment Mode", options=options["payment_modes"], key="explorer_modes")
        with f5:
            st.multiselect("Review Status", options=options["review_statuses"], key="explorer_statuses")

    sort_by, descending = SORT_OPTIONS[st.session_state["explorer_sort_label"]]
    filtered_claims = apply_explorer_query(
        all_claims,
        search=st.session_state["explorer_search"],
        departments=st.session_state["explorer_depts"],
        categories=st.session_state["explorer_cats"],
        months=st.session_state["explorer_months"],
        payment_modes=st.session_state["explorer_modes"],
        flag_filter=st.session_state["explorer_flag_filter"],
        review_statuses=st.session_state["explorer_statuses"],
        sort_by=sort_by,
        descending=descending,
    )

    # KPI Summary Strip
    total_spend = sum(int(c["amount_inr"]) for c in filtered_claims)
    flagged_count = sum(1 for c in filtered_claims if c.get("is_flagged"))
    dup_count = sum(1 for c in filtered_claims if c.get("is_duplicate"))
    uncat_count = sum(1 for c in filtered_claims if not (c.get("category") or "").strip())

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Matching Claims", f"{len(filtered_claims)} / {len(all_claims)}")
    k2.metric("Matching Spend", format_inr(total_spend))
    k3.metric("Flagged Claims", flagged_count)
    k4.metric("Duplicates", dup_count)
    k5.metric("Uncategorised", uncat_count)

    if not filtered_claims:
        st.info("No claims match the current search and filter criteria. Click **Clear** to reset filters.")
        return

    # Table + Export Header
    tbl_hdr_left, tbl_hdr_right = st.columns([3, 1])
    with tbl_hdr_left:
        st.markdown("#### Claims Table *(click any row to inspect details & flags below)*")
    with tbl_hdr_right:
        st.download_button(
            "⬇️ Export Filtered CSV",
            data=claims_to_csv_bytes(filtered_claims),
            file_name="spendsense_claims_filtered.csv",
            mime="text/csv",
            width="stretch",
        )

    table_rows = [
        {
            "Claim ID": c["claim_id"],
            "Date": c["claim_date"],
            "Employee": f"{c['employee_name']} ({c['employee_id']})",
            "Department": c["department"],
            "Category": c["category"] if c.get("category") else "⚠️ Uncategorised",
            "Merchant": c["merchant"],
            "Amount (INR)": int(c["amount_inr"]),
            "Payment": c["payment_mode"],
            "Flags": _flag_summary_badge(c),
            "Review": c.get("review_status") or "Pending",
        }
        for c in filtered_claims
    ]
    df = pd.DataFrame(table_rows)

    event = st.dataframe(
        df,
        width="stretch",
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "Amount (INR)": st.column_config.NumberColumn("Amount (₹)", format="₹%d"),
        },
        height=380,
    )

    selected_claim: Dict[str, Any] = filtered_claims[0]
    selected_rows = event.selection.rows if event and hasattr(event, "selection") else []
    if selected_rows:
        row_idx = selected_rows[0]
        if 0 <= row_idx < len(filtered_claims):
            selected_claim = filtered_claims[row_idx]
            st.session_state["explorer_selected_claim_id"] = selected_claim["claim_id"]
    else:
        # Allow quick dropdown selection or preserve previous selection if still in filtered list
        filtered_ids = [c["claim_id"] for c in filtered_claims]
        prev_id = st.session_state.get("explorer_selected_claim_id")
        default_idx = filtered_ids.index(prev_id) if prev_id in filtered_ids else 0
        chosen_id = st.selectbox(
            "Or jump directly to a Claim ID",
            options=filtered_ids,
            index=default_idx,
            format_func=lambda cid: next(
                (
                    f"{c['claim_id']} — {c['employee_name']} · {c['merchant']} · {format_inr(c['amount_inr'])}"
                    for c in filtered_claims
                    if c["claim_id"] == cid
                ),
                cid,
            ),
        )
        st.session_state["explorer_selected_claim_id"] = chosen_id
        selected_claim = next(c for c in filtered_claims if c["claim_id"] == chosen_id)

    st.divider()
    all_claims_by_id = {c["claim_id"]: c for c in all_claims}
    _render_claim_detail(selected_claim, all_claims_by_id)


if __name__ == "__main__":
    main()
