"""Export page."""
from __future__ import annotations

import streamlit as st

from api_client import api


def render() -> None:
    st.title("Export Centre")
    title = st.text_input("Report title", value="Weekly analytics report")
    content = st.text_area("Report content", height=240,
                           value="Replace this with analysis content or paste an answer from chat.")
    fmt = st.radio("Format", ["pdf", "csv", "sheets"], horizontal=True)

    if st.button("Generate"):
        resp = api.post("/report/", json={
            "title": title, "content": content, "format": fmt,
        })
        if resp.status_code != 200:
            st.error(resp.text)
            return
        data = resp.json()
        st.success(f"Report {data['id']} created.")
        if data.get("url"):
            st.markdown(f"[Download / open]({data['url']})")
        st.json(data)
