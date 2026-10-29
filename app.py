"""LearnGuard Streamlit entrance."""

from __future__ import annotations

import streamlit as st

from src.ui.dashboard import render_dashboard

st.set_page_config(page_title="LearnGuard", page_icon="🎓", layout="wide")
render_dashboard()
