"""Streamlit screen for Member 4: Policy Review (UI only via api_client)."""

import sys
from pathlib import Path
from typing import Any, Dict, List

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
    reset_claim,
)


def render_policy_review_page() -> None:
    """Render Screen 4: Policy Review using shared api_client helpers."""
    try:
        st.set_page_config(page_title="SpendSense - Policy Review", layout="wide")
    except Exception:
        pass

    st.title("Policy Review")
    st.caption("Review policy violations, duplicates, and > ₹25,000 claims.")

    if "policy_flash" in st.session_state:
        ok, msg = st.session_state.pop("policy_flash")
        if ok:
            st.success(msg)
        else:
            st.error(msg)

    with st.spinner("Loading flagged claims..."):
        ok_sum, summary, err_sum = get_policy_summary()
        ok_flags, flagged_claims, err_flags = get_policy_flags()
        ok_rules, rules, _ = get_policy_rules()

    if not ok_sum or not ok_flags:
        st.error(err_sum or err_flags or "Failed to load Policy Review data.")
        st.info("Ensure the FastAPI server is running (`uvicorn app.main:app --reload --port 8000`).")
        return

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Flagged Claims", f"{summary['total_flagged']} / {summary['total_claims']}")
    col2.metric("Pending", summary["pending_count"])
    col3.metric("Approved", summary["approved_count"])
    col4.metric("Rejected", summary["rejected_count"])

    if ok_rules and rules:
        with st.expander("Active Policy Rules (from expense_policy.csv)", expanded=False):
            for rule in rules:
                limit_text = f" — Limit: ₹{rule['limit_inr']:,}" if rule.get("limit_inr") else ""
                st.write(f"- **{rule['category']}**: {rule['rule']}{limit_text}")

    st.divider()

    f1, f2, f3 = st.columns([1, 1, 2])
    status_filter = f1.selectbox("Filter by Status", ["All", "Pending", "Approved", "Rejected"])
    rule_codes = sorted(
        {flag["rule_code"] for item in flagged_claims for flag in item["flags"]}
    )
    rule_filter = f2.selectbox("Filter by Rule", ["All", *rule_codes])
    search_text = f3.text_input("Search Claim ID / Employee / Merchant", value="").strip().lower()

    filtered: List[Dict[str, Any]] = []
    for item in flagged_claims:
        claim = item["claim"]
        review = item["review"]
        flags = item["flags"]

        if status_filter != "All" and review["status"] != status_filter:
            continue
        if rule_filter != "All" and not any(f["rule_code"] == rule_filter for f in flags):
            continue
        if search_text:
            haystack = (
                f"{claim['claim_id']} {claim['employee_name']} {claim['merchant']}"
            ).lower()
            if search_text not in haystack:
                continue
        filtered.append(item)

    st.subheader(f"Flagged Claims ({len(filtered)})")
    if not filtered:
        st.info("No flagged claims match the current filters.")
        return

    for item in filtered:
        claim = item["claim"]
        flags = item["flags"]
        review = item["review"]
        claim_id = claim["claim_id"]

        header = (
            f"[{review['status']}] {claim_id} · {claim['employee_name']} "
            f"({claim['department']}) · {claim['merchant']} · ₹{claim['amount_inr']:,} "
            f"· {len(flags)} flag(s)"
        )
        with st.expander(header, expanded=(review["status"] == "Pending")):
            left, right = st.columns([3, 2])

            with left:
                st.markdown(
                    f"**Date:** {claim['claim_date']} | "
                    f"**Category:** {claim['category'] or 'Uncategorised'} | "
                    f"**Payment:** {claim['payment_mode']}"
                )
                st.markdown(f"**Description:** {claim['description']}")
                st.markdown("**Flags & Reasons:**")
                for flag in flags:
                    prefix = "[HIGH]" if flag["severity"] == "high" else "[POLICY]"
                    st.warning(f"{prefix} **{flag['rule_code']}**: {flag['reason']}")

            with right:
                st.markdown(f"**Current Status:** `{review['status']}`")
                if review.get("updated_at"):
                    st.caption(f"Last updated: {review['updated_at']}")

                comment_val = st.text_area(
                    "Reviewer Comment",
                    value=review.get("comment", ""),
                    key=f"comment_{claim_id}",
                    placeholder="Enter reason (required for Reject, Duplicate override, or > ₹25,000)...",
                    height=90,
                )

                b1, b2, b3 = st.columns(3)
                if b1.button("Approve", key=f"approve_{claim_id}", type="primary"):
                    ok, _, msg = approve_claim(claim_id, comment_val)
                    st.session_state["policy_flash"] = (ok, msg)
                    st.rerun()

                if b2.button("Reject", key=f"reject_{claim_id}"):
                    ok, _, msg = reject_claim(claim_id, comment_val)
                    st.session_state["policy_flash"] = (ok, msg)
                    st.rerun()

                if b3.button("Reset", key=f"reset_{claim_id}"):
                    ok, _, msg = reset_claim(claim_id)
                    if ok:
                        st.session_state.pop(f"comment_{claim_id}", None)
                    st.session_state["policy_flash"] = (ok, msg)
                    st.rerun()


if __name__ == "__main__":
    render_policy_review_page()
