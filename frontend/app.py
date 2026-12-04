"""Main Streamlit entrypoint for SpendSense – Expense Claim Analyser."""

import streamlit as st

from utils.ui_helpers import inject_global_styles

st.set_page_config(
    page_title="SpendSense – Expense Claim Analyser",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_styles()
st.switch_page("pages/1_Upload_Overview.py")
