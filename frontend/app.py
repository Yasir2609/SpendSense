"""Main Streamlit entry point for SpendSense – Expense Claim Analyser."""

from __future__ import annotations

import html
import sys
from pathlib import Path

import streamlit as st

FRONTEND_DIR = Path(__file__).resolve().parent
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from utils.ui_helpers import (  # noqa: E402
    fetch_sidebar_summary_safe,
    inject_custom_css,
)

PAGE_DEFINITIONS: list[tuple[str, str, str, bool]] = [
    ("pages/1_Upload_Overview.py", "Upload & Overview", "☁️", False),
    ("pages/2_Spend_Dashboard.py", "Spend Dashboard", "📊", True),
    ("pages/3_Claims_Explorer.py", "Claims Explorer", "🔎", False),
    ("pages/4_Policy_Review.py", "Policy Review", "🛡️", False),
    ("pages/5_Ask_SpendSense.py", "Ask SpendSense", "💬", False),
]


def _build_navigation_pages() -> list[st.Page]:
    """Register available non-empty page modules for Streamlit navigation."""
    pages: list[st.Page] = []
    for rel_path, title, icon, is_default in PAGE_DEFINITIONS:
        full_path = FRONTEND_DIR / rel_path
        if full_path.exists() and full_path.stat().st_size > 0:
            pages.append(st.Page(rel_path, title=title, icon=icon, default=is_default))
    return pages


def configure_app() -> None:
    """Configure page metadata, global styling, and multipage navigation."""
    st.set_page_config(
        page_title="SpendSense – Spend Dashboard",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_custom_css()
    st.session_state["spendsense_configured"] = True

    logo_path = FRONTEND_DIR / "utils" / "logo.svg"
    if logo_path.exists():
        st.logo(str(logo_path), size="large")

    pages = _build_navigation_pages()
    navigation = st.navigation(pages)

    summary = fetch_sidebar_summary_safe()
    with st.sidebar:
        if summary is not None:
            flagged_count = (
                summary.get("flagged_pending_count")
                or summary.get("flagged_claims_count")
                or 0
            )
            total_claims = summary.get("total_claims") or 0
            dataset_name = summary.get("dataset_name") or (
                "Active dataset" if total_claims else "No dataset loaded"
            )
            if flagged_count:
                st.markdown(
                    f"""
                    <div class="ss-sidebar-badge">
                        <span>Flagged queue</span>
                        <span class="ss-sidebar-badge-pill">{int(flagged_count)}</span>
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
        else:
            st.markdown(
                """
                <div class="ss-sidebar-footer">
                    <div class="ss-sidebar-footer-label">Backend status</div>
                    <div class="ss-sidebar-footer-name">Awaiting FastAPI API</div>
                    <div class="ss-sidebar-footer-meta">Start backend on port 8000</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    navigation.run()


if __name__ == "__main__":
    configure_app()
