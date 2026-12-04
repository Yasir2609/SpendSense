"""Ask SpendSense questions against the shared claims database."""

import pandas as pd
import streamlit as st

from utils.api_client import ask_question
from utils.ui_helpers import inject_global_styles, render_sidebar_chrome

if not st.session_state.get("spendsense_configured"):
    st.set_page_config(
        page_title="Ask SpendSense",
        page_icon="💬",
        layout="wide",
        initial_sidebar_state="expanded",
    )

inject_global_styles()
render_sidebar_chrome()

st.markdown('<h1 class="ss-page-title">Ask SpendSense</h1>', unsafe_allow_html=True)
st.caption("Ask a question about the claims currently stored in the shared SpendSense database.")

with st.form("ask_spendsense_form"):
    question = st.text_area(
        "Your question",
        placeholder="For example: Which department spent the most in October 2026?",
        max_chars=500,
        height=100,
    )
    submitted = st.form_submit_button("Ask", type="primary", use_container_width=True)

if submitted:
    if len(question.strip()) < 3:
        st.warning("Enter a question with at least 3 characters.")
    else:
        with st.spinner("Checking claims and preparing an answer..."):
            result = ask_question(question.strip())
        if not result.get("success"):
            st.error(result.get("message", "Could not answer that question."))
        else:
            data = result.get("data") or {}
            answer = str(data.get("answer") or "No answer was returned.")
            with st.container(border=True):
                st.markdown("#### Answer")
                st.write(answer)

            calculation = data.get("calculation") or {}
            rows = calculation.get("results") or []
            if rows:
                st.markdown("#### Calculated results")
                frame = pd.DataFrame(rows)
                if "spend" in frame.columns:
                    frame["spend"] = frame["spend"].map(
                        lambda value: f"₹{int(value):,}"
                    )
                st.dataframe(frame, hide_index=True, use_container_width=True)
                st.caption(f"Based on {calculation.get('claim_count', 0)} matching claim(s).")

            providers = data.get("providers") or []
            if providers:
                st.caption("Answer prepared using: " + ", ".join(map(str, providers)))
