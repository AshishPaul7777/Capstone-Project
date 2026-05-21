"""Chat page with persistent sessions + per-session analytics."""
from __future__ import annotations

import uuid

import streamlit as st

from api_client import api


def _load_session(session_id: str) -> None:
    """Replace current session_id and reload its message history from backend."""
    st.session_state["session_id"] = session_id
    st.session_state["messages"] = []
    resp = api.get(f"/sessions/{session_id}/messages")
    if resp.status_code == 200:
        for m in resp.json():
            if m.get("user_message"):
                st.session_state["messages"].append({"role": "user", "content": m["user_message"]})
            if m.get("bot_response"):
                st.session_state["messages"].append(
                    {"role": "assistant", "content": m["bot_response"], "sources": []}
                )


def _new_chat() -> None:
    st.session_state["session_id"] = str(uuid.uuid4())
    st.session_state["messages"] = []


def _delete_session(session_id: str) -> None:
    resp = api.delete(f"/sessions/{session_id}")
    if resp.status_code != 200:
        st.sidebar.error(f"Delete failed: {resp.text}")
        return
    # If the deleted session was the active one, start fresh
    if st.session_state.get("session_id") == session_id:
        _new_chat()


def _render_sidebar() -> None:
    st.sidebar.markdown("---")
    if st.sidebar.button("➕ New chat", use_container_width=True):
        _new_chat()
        st.rerun()

    st.sidebar.subheader("Past chats")
    resp = api.get("/sessions/")
    if resp.status_code != 200:
        st.sidebar.caption("Could not load sessions.")
        return
    sessions = resp.json()
    if not sessions:
        st.sidebar.caption("No past chats yet.")
        return

    current = st.session_state.get("session_id")
    confirm_key = "_pending_delete"
    pending = st.session_state.get(confirm_key)

    for s in sessions[:25]:
        prefix = "✅ " if s["id"] == current else ""
        label = f"{prefix}{s['title'] or 'Untitled'} ({s['message_count']})"
        col_select, col_del = st.sidebar.columns([5, 1])
        if col_select.button(label, key=f"sess_{s['id']}", use_container_width=True):
            _load_session(s["id"])
            st.rerun()
        if pending == s["id"]:
            if col_del.button("✔", key=f"confirm_{s['id']}", help="Confirm delete"):
                _delete_session(s["id"])
                st.session_state[confirm_key] = None
                st.rerun()
        else:
            if col_del.button("🗑", key=f"del_{s['id']}", help="Delete this chat"):
                st.session_state[confirm_key] = s["id"]
                st.rerun()


def _render_analytics() -> None:
    with st.expander("📊 Session analytics", expanded=False):
        sid = st.session_state["session_id"]
        resp = api.get(f"/sessions/{sid}/analytics")
        if resp.status_code != 200:
            st.caption("Send a message first to create this session.")
            return
        data = resp.json()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Messages", data.get("message_count", 0))
        c2.metric("Avg resp (ms)", f"{data.get('avg_response_ms', 0):.0f}")
        c3.metric("Cache hits", data.get("cached_hits", 0))
        c4.metric("👍 / 👎", f"{data.get('feedback_positive', 0)} / {data.get('feedback_negative', 0)}")

        c5, c6, c7 = st.columns(3)
        c5.metric("RAGAS faithfulness", f"{data.get('ragas_faithfulness', 0):.2f}")
        c6.metric("RAGAS relevance", f"{data.get('ragas_answer_relevance', 0):.2f}")
        c7.metric("RAGAS ctx precision", f"{data.get('ragas_context_precision', 0):.2f}")

        st.caption(f"Session `{sid[:8]}` · created {data.get('created_at', '')}")


def _render_export_button() -> None:
    sid = st.session_state["session_id"]
    if st.button("📄 Export this session as PDF", use_container_width=True):
        with st.spinner("Generating PDF..."):
            resp = api.get(f"/sessions/{sid}/export")
        if resp.status_code == 200:
            data = resp.json()
            url = data.get("url")
            if url:
                st.success("PDF ready.")
                st.markdown(f"**[⬇ Download PDF]({url})** — link valid 24h")
            else:
                st.warning("PDF generated but no download URL was returned.")
        else:
            st.error(f"Export failed: {resp.text}")


def render() -> None:
    st.title("Chat")
    _render_sidebar()
    _render_export_button()
    _render_analytics()

    if "messages" not in st.session_state:
        st.session_state["messages"] = []

    # Process pending input FIRST so the new message lands in history
    pending = st.chat_input("Ask about chatbot logs, metrics, anomalies...")
    if pending:
        st.session_state["messages"].append({"role": "user", "content": pending})
        with st.spinner("Thinking..."):
            resp = api.post("/chat/", json={
                "message": pending,
                "session_id": st.session_state["session_id"],
            })
        if resp.status_code == 200:
            data = resp.json()
            st.session_state["messages"].append({
                "role": "assistant",
                "content": data.get("response", ""),
                "sources": data.get("sources", []),
                "query_id": data.get("query_id"),
                "feedback": None,
            })
        else:
            st.error(resp.text)

    # Render full conversation (buttons persist across reruns now)
    for idx, msg in enumerate(st.session_state["messages"]):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("sources"):
                st.caption("Sources: " + ", ".join(msg["sources"]))
            qid = msg.get("query_id")
            if msg["role"] == "assistant" and qid:
                c1, c2, c3 = st.columns([1, 1, 8])
                fb = msg.get("feedback")
                if c1.button("👍", key=f"up_{idx}_{qid}", disabled=fb is not None):
                    api.post("/feedback/", json={
                        "query_id": qid,
                        "session_id": st.session_state["session_id"],
                        "rating": 1,
                    })
                    st.session_state["messages"][idx]["feedback"] = "up"
                    st.rerun()
                if c2.button("👎", key=f"down_{idx}_{qid}", disabled=fb is not None):
                    api.post("/feedback/", json={
                        "query_id": qid,
                        "session_id": st.session_state["session_id"],
                        "rating": -1,
                    })
                    st.session_state["messages"][idx]["feedback"] = "down"
                    st.rerun()
                if fb == "up":
                    c3.caption("👍 Recorded")
                elif fb == "down":
                    c3.caption("👎 Recorded")
