"""Upload & Overview screen (Member 1) for SpendSense."""

from datetime import datetime
import html
import pandas as pd
import streamlit as st

from utils.api_client import (
    categorise_missing_claims,
    get_overview,
    load_sample_dataset,
    save_claim_category,
    upload_csv_files,
)
from utils.ui_helpers import (
    format_date_range,
    format_display_date,
    format_inr,
    inject_global_styles,
    render_kpi_card,
    render_sidebar,
)

st.set_page_config(
    page_title="Upload & Overview · SpendSense",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_styles()


def _init_session_state() -> None:
    """Initialize temporary UI state keys for Upload & Overview."""
    st.session_state.setdefault("dataset_label", None)
    st.session_state.setdefault("ai_suggestions", [])
    st.session_state.setdefault("ai_allowed_categories", [])
    st.session_state.setdefault("ai_provider", None)


def _resolve_dataset_label(total_claims: int) -> str:
    """Return a clean label describing the currently loaded dataset."""
    saved_label = st.session_state.get("dataset_label")
    if saved_label:
        return str(saved_label)
    if total_claims > 0:
        return "Saved SQLite dataset"
    return "No dataset loaded"


def _build_preview_dataframe(preview_claims: list[dict]) -> pd.DataFrame:
    """Build the Claims preview table matching the Upload & Overview design."""
    rows: list[dict[str, str]] = []
    for claim in preview_claims:
        flags = claim.get("policy_flags") or []
        flag_labels: list[str] = []
        if claim.get("is_duplicate"):
            flag_labels.append("Duplicate")
        for flag in flags:
            if isinstance(flag, dict) and flag.get("reason"):
                flag_labels.append(str(flag["reason"]))
            elif isinstance(flag, str):
                flag_labels.append(flag)

        rows.append(
            {
                "Claim": str(claim.get("claim_id", "")),
                "Employee": str(claim.get("employee_name", "")),
                "Date": format_display_date(claim.get("claim_date")),
                "Category": claim.get("category") or "— Missing —",
                "Amount": format_inr(claim.get("amount_inr", 0)),
                "Flags": " · ".join(flag_labels),
            }
        )
    return pd.DataFrame(rows)


def _build_full_dataframe(preview_claims: list[dict]) -> pd.DataFrame:
    """Flatten standard and extra CSV columns for full inspection."""
    rows: list[dict] = []
    for claim in preview_claims:
        base = {
            "claim_id": claim.get("claim_id"),
            "employee_id": claim.get("employee_id"),
            "employee_name": claim.get("employee_name"),
            "department": claim.get("department"),
            "claim_date": claim.get("claim_date"),
            "category": claim.get("category") or "",
            "merchant": claim.get("merchant"),
            "description": claim.get("description", ""),
            "amount_inr": claim.get("amount_inr"),
            "payment_mode": claim.get("payment_mode"),
        }
        extra = claim.get("extra_data") or {}
        if isinstance(extra, dict):
            base.update(extra)
        rows.append(base)
    return pd.DataFrame(rows)


def _render_ai_categorise_section(missing_count: int) -> None:
    """Render the AI Auto-Categorise workflow for missing-category claims."""
    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        top_left, top_right = st.columns([3, 1])
        with top_left:
            st.markdown("#### AI Auto-Categorise")
            st.caption(
                f"{missing_count} claim(s) currently have an empty category. "
                "Generate AI suggestions from merchant and description, then accept or edit before saving."
            )
        with top_right:
            run_ai = st.button(
                "✨ Suggest categories",
                use_container_width=True,
                disabled=(missing_count == 0),
                type="primary",
            )

        if run_ai:
            with st.spinner("Asking AI to suggest categories..."):
                ai_res = categorise_missing_claims()
            if ai_res.get("success"):
                data = ai_res.get("data") or {}
                st.session_state["ai_suggestions"] = data.get("suggestions") or []
                st.session_state["ai_allowed_categories"] = (
                    data.get("allowed_categories") or []
                )
                st.session_state["ai_provider"] = data.get("provider")
                st.success(ai_res.get("message", "Suggestions ready."))
            else:
                st.error(ai_res.get("message", "AI categorisation failed."))

        suggestions = st.session_state.get("ai_suggestions") or []
        allowed_categories = st.session_state.get("ai_allowed_categories") or []
        provider_used = st.session_state.get("ai_provider")

        if suggestions and allowed_categories:
            if provider_used:
                st.caption(f"Suggestions generated using **{provider_used.upper()}**. Review and save each claim below:")

            for item in suggestions:
                cid = item["claim_id"]
                c_info, c_select, c_btn = st.columns([3.2, 2.0, 0.9])
                with c_info:
                    st.markdown(
                        f"**{cid}** · {item.get('merchant', '')} · "
                        f"{format_inr(item.get('amount_inr', 0))}"
                    )
                    desc = item.get("description") or "No description"
                    st.caption(f"{item.get('employee_name', '')} — {desc}")
                    if not item.get("is_valid") and item.get("error"):
                        st.warning(item["error"])

                with c_select:
                    suggested = item.get("suggested_category")
                    default_index = (
                        allowed_categories.index(suggested)
                        if suggested in allowed_categories
                        else 0
                    )
                    chosen_cat = st.selectbox(
                        f"Category for {cid}",
                        options=allowed_categories,
                        index=default_index,
                        key=f"ai_cat_select_{cid}",
                        label_visibility="collapsed",
                    )

                with c_btn:
                    if st.button("Save", key=f"ai_save_{cid}", use_container_width=True):
                        with st.spinner(f"Saving {cid}..."):
                            save_res = save_claim_category(cid, chosen_cat)
                        if save_res.get("success"):
                            st.session_state["ai_suggestions"] = [
                                s for s in suggestions if s["claim_id"] != cid
                            ]
                            st.success(f"Saved {cid} as '{chosen_cat}'.")
                            st.rerun()
                        else:
                            st.error(save_res.get("message", "Failed to save category."))


_init_session_state()

with st.spinner("Loading overview from SpendSense backend..."):
    overview_res = get_overview()

if not overview_res.get("success"):
    render_sidebar(total_claims=0, dataset_label="Backend unavailable")
    st.error(overview_res.get("message", "Could not load overview from backend."))
    st.stop()

overview = overview_res.get("data") or {}
total_claims = int(overview.get("total_claims", 0))
total_amount_inr = int(overview.get("total_amount_inr", 0))
start_date = overview.get("start_date")
end_date = overview.get("end_date")
missing_category_count = int(overview.get("missing_category_count", 0))
duplicate_count = int(overview.get("duplicate_count", 0))
policy_rule_count = int(overview.get("policy_rule_count", 0))
preview_claims = overview.get("preview_claims") or []
policy_rules = overview.get("policy_rules") or []

dataset_label = _resolve_dataset_label(total_claims)
render_sidebar(total_claims=total_claims, dataset_label=dataset_label)

# Header Row
header_left, header_right = st.columns([3.5, 1.3])
with header_left:
    st.markdown('<h1 class="ss-page-title">Upload &amp; Overview</h1>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="ss-page-subtitle">Active dataset: {html.escape(dataset_label)} · '
        f'{policy_rule_count} policy rules</div>',
        unsafe_allow_html=True,
    )
with header_right:
    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
    if st.button("✨ Load sample dataset", use_container_width=True):
        with st.spinner("Loading sample dataset into SQLite..."):
            sample_res = load_sample_dataset()
        if sample_res.get("success"):
            st.session_state["dataset_label"] = "Sample dataset"
            st.session_state["ai_suggestions"] = []
            st.rerun()
        else:
            st.error(sample_res.get("message", "Failed to load sample dataset."))

st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

# Dual CSV Uploaders
up_left, up_right = st.columns(2)
with up_left:
    claims_file = st.file_uploader(
        "expense_claims.csv",
        type=["csv"],
        help="Required columns: claim_id, employee_id, employee_name, department, claim_date, category, merchant, description, amount_inr, payment_mode",
        key="claims_csv_uploader",
    )
with up_right:
    policy_file = st.file_uploader(
        "expense_policy.csv (optional)",
        type=["csv"],
        help="Required columns: category, rule, limit_inr",
        key="policy_csv_uploader",
    )

if claims_file is not None or policy_file is not None:
    btn_col, _ = st.columns([1.4, 3.6])
    with btn_col:
        if st.button("Upload & overwrite selected CSV(s)", type="primary", use_container_width=True):
            with st.spinner("Validating and importing CSV data..."):
                upload_res = upload_csv_files(
                    claims_file=claims_file,
                    policy_file=policy_file,
                )
            if upload_res.get("success"):
                if claims_file is not None:
                    st.session_state["dataset_label"] = claims_file.name
                    st.session_state["ai_suggestions"] = []
                st.success(upload_res.get("message", "CSV imported successfully."))
                st.rerun()
            else:
                st.error(upload_res.get("message", "CSV import failed."))

st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)

# 5 KPI Cards Row
kpi_cols = st.columns(5)
with kpi_cols[0]:
    render_kpi_card(
        label="TOTAL CLAIMS",
        value_html=str(total_claims),
        icon="📚",
        icon_bg="#ECFDF5",
        icon_color="#059669",
    )
with kpi_cols[1]:
    render_kpi_card(
        label="TOTAL SPEND",
        value_html=format_inr(total_amount_inr),
        icon="₹",
        icon_bg="#ECFDF5",
        icon_color="#059669",
    )
with kpi_cols[2]:
    render_kpi_card(
        label="DATE RANGE",
        value_html=format_date_range(start_date, end_date),
        icon="📅",
        icon_bg="#ECFDF5",
        icon_color="#059669",
        compact_value=True,
    )
with kpi_cols[3]:
    render_kpi_card(
        label="MISSING CATEGORY",
        value_html=str(missing_category_count),
        icon="🏷️",
        icon_bg="#FEF3C7",
        icon_color="#D97706",
    )
with kpi_cols[4]:
    dup_sub = f"{duplicate_count} duplicate match(es)" if duplicate_count else ""
    render_kpi_card(
        label="DUPLICATE CLAIMS",
        value_html=str(duplicate_count),
        icon="📑",
        icon_bg="#FEE2E2",
        icon_color="#DC2626",
        subtext=dup_sub,
    )

st.markdown("<div style='height:1.1rem;'></div>", unsafe_allow_html=True)

# Claims Preview Card
with st.container(border=True):
    prev_left, prev_right = st.columns([4, 1.2])
    with prev_left:
        st.markdown("#### Claims preview")
    with prev_right:
        if st.button("Open explorer →", use_container_width=True):
            st.switch_page("pages/3_Claims_Explorer.py")

    if preview_claims:
        preview_df = _build_preview_dataframe(preview_claims)
        st.dataframe(
            preview_df,
            use_container_width=True,
            hide_index=True,
            height=380,
        )
        with st.expander("View all CSV columns & active policy rules"):
            st.markdown("**All imported claims columns (including extra columns):**")
            st.dataframe(
                _build_full_dataframe(preview_claims),
                use_container_width=True,
                hide_index=True,
                height=260,
            )
            if policy_rules:
                st.markdown("**Active policy rules in SQLite:**")
                policy_rows = []
                for rule in policy_rules:
                    row = {
                        "category": rule.get("category"),
                        "rule": rule.get("rule"),
                        "limit_inr": rule.get("limit_inr"),
                    }
                    extra = rule.get("extra_data") or {}
                    if isinstance(extra, dict):
                        row.update(extra)
                    policy_rows.append(row)
                st.dataframe(
                    pd.DataFrame(policy_rows),
                    use_container_width=True,
                    hide_index=True,
                )
    else:
        st.info(
            "No claims loaded yet. Upload `expense_claims.csv` above or click **Load sample dataset**."
        )

if total_claims > 0:
    _render_ai_categorise_section(missing_category_count)
