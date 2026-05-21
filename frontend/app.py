"""Streamlit multi-page entrypoint."""
from __future__ import annotations

import uuid

import streamlit as st

st.set_page_config(page_title="AI Analytics Assistant", layout="wide")

if "jwt" not in st.session_state:
    st.session_state["jwt"] = ""
if "session_id" not in st.session_state:
    st.session_state["session_id"] = str(uuid.uuid4())

st.sidebar.title("AI Analytics Assistant")
st.sidebar.caption(f"Session: `{st.session_state['session_id'][:8]}`")

page = st.sidebar.radio("Navigate", ["Dashboard", "Chat", "Prompt Lab", "Export"])

if page == "Dashboard":
    from views.dashboard import render
elif page == "Chat":
    from views.chat import render
elif page == "Prompt Lab":
    from views.prompt_lab import render
else:
    from views.export import render

render()
