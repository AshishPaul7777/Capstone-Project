"""Prompt Lab — COSTAR / RISEN / CoT + A/B side-by-side compare.

All form state persists across page switches via shadow-state pattern
(non-widget keys that survive widget unmounting).
"""
from __future__ import annotations

import uuid

import streamlit as st

from api_client import api

# Shadow keys (NOT widget keys) — these survive page switches.
SHADOW_FIELDS = {
    "pl_framework": "COSTAR",
    "pl_context": "",
    "pl_objective": "",
    "pl_style": "",
    "pl_tone": "",
    "pl_audience": "",
    "pl_response_fmt": "",
    "pl_role": "",
    "pl_instructions": "",
    "pl_steps": "",
    "pl_end_goal": "",
    "pl_narrowing": "",
    "pl_cot_prompt": "",
    "pl_last_a": None,   # {"response":..., "query_id":...}
    "pl_last_b": None,
    "pl_last_winner": None,
}


def _init_state() -> None:
    for k, v in SHADOW_FIELDS.items():
        st.session_state.setdefault(k, v)


def _clear_form() -> None:
    for k, v in SHADOW_FIELDS.items():
        st.session_state[k] = v


def _widget(label, shadow_key, area=False) -> None:
    """Render a text widget bound to a shadow key. The widget uses a
    different key from the shadow, and an on_change callback syncs them."""
    widget_key = f"{shadow_key}__w"
    # Push current shadow value into the widget's initial state for this run.
    if widget_key not in st.session_state:
        st.session_state[widget_key] = st.session_state[shadow_key]

    def _sync():
        st.session_state[shadow_key] = st.session_state[widget_key]

    if area:
        st.text_area(label, key=widget_key, on_change=_sync)
    else:
        st.text_input(label, key=widget_key, on_change=_sync)


def _assemble() -> str:
    s = st.session_state
    fw = s["pl_framework"]
    if fw == "COSTAR":
        return (
            f"Context: {s['pl_context']}\nObjective: {s['pl_objective']}\n"
            f"Style: {s['pl_style']}\nTone: {s['pl_tone']}\n"
            f"Audience: {s['pl_audience']}\nResponse: {s['pl_response_fmt']}"
        )
    if fw == "RISEN":
        return (
            f"Role: {s['pl_role']}\nInstructions: {s['pl_instructions']}\n"
            f"Steps: {s['pl_steps']}\nEnd goal: {s['pl_end_goal']}\n"
            f"Narrowing: {s['pl_narrowing']}"
        )
    return f"{s['pl_cot_prompt']}\n\nThink step by step."


def _run_variant(prompt: str, variant: str) -> dict | None:
    """Force the backend to use variant A or B. Uses a fresh session_id so
    rows in ab_results stay distinct per run."""
    resp = api.post("/ab/", json={
        "query": prompt,
        "session_id": f"pl-{variant}-{uuid.uuid4()}",
        "force_variant": variant,
    })
    if resp.status_code != 200:
        st.error(f"Variant {variant} failed: {resp.text}")
        return None
    return resp.json()


def render() -> None:
    _init_state()
    st.title("Prompt Lab")

    top1, top2 = st.columns([3, 1])
    fw_widget_key = "pl_framework__w"
    if fw_widget_key not in st.session_state:
        st.session_state[fw_widget_key] = st.session_state["pl_framework"]

    def _sync_fw():
        st.session_state["pl_framework"] = st.session_state[fw_widget_key]

    top1.selectbox(
        "Framework", ["COSTAR", "RISEN", "Chain-of-Thought"],
        key=fw_widget_key, on_change=_sync_fw,
    )
    if top2.button("🧹 Clear form", use_container_width=True):
        _clear_form()
        # Also clear the live widget keys so they refresh
        for k in list(st.session_state.keys()):
            if isinstance(k, str) and k.endswith("__w"):
                del st.session_state[k]
        st.rerun()

    fw = st.session_state["pl_framework"]

    if fw == "COSTAR":
        c1, c2 = st.columns(2)
        with c1: _widget("Context", "pl_context", area=True)
        with c2: _widget("Objective", "pl_objective", area=True)
        c3, c4 = st.columns(2)
        with c3: _widget("Style", "pl_style")
        with c4: _widget("Tone", "pl_tone")
        c5, c6 = st.columns(2)
        with c5: _widget("Audience", "pl_audience")
        with c6: _widget("Response format", "pl_response_fmt")
    elif fw == "RISEN":
        _widget("Role", "pl_role", area=True)
        _widget("Instructions", "pl_instructions", area=True)
        _widget("Steps", "pl_steps", area=True)
        _widget("End goal", "pl_end_goal", area=True)
        _widget("Narrowing", "pl_narrowing", area=True)
    else:
        _widget("Prompt", "pl_cot_prompt", area=True)

    prompt = _assemble()
    st.subheader("Assembled prompt")
    st.code(prompt)

    st.subheader("Deploy as variant")
    v1, v2, v3 = st.columns(3)
    if v1.button("⚡ Compare A vs B", use_container_width=True):
        with st.spinner("Running both variants in parallel..."):
            st.session_state["pl_last_a"] = _run_variant(prompt, "A")
            st.session_state["pl_last_b"] = _run_variant(prompt, "B")

    if v2.button("Run as A/B (random)", use_container_width=True):
        with st.spinner("Sending to /ab..."):
            resp = api.post("/ab/", json={
                "query": prompt,
                "session_id": st.session_state["session_id"],
            })
        if resp.status_code == 200:
            data = resp.json()
            key = "pl_last_a" if data.get("variant") == "A" else "pl_last_b"
            st.session_state[key] = data

    if v3.button("Show winner", use_container_width=True):
        resp = api.get("/ab/winner")
        if resp.status_code == 200:
            st.session_state["pl_last_winner"] = resp.json()
        else:
            st.error(resp.text)

    a = st.session_state["pl_last_a"]
    b = st.session_state["pl_last_b"]

    if a or b:
        st.markdown("---")
        st.subheader("Variant comparison")
        ca, cb = st.columns(2)
        with ca:
            st.markdown("### 🅰 Variant A")
            if a:
                st.markdown(a.get("response", ""))
                st.caption(f"query_id `{a.get('query_id','')}`")
            else:
                st.caption("Not run yet.")
        with cb:
            st.markdown("### 🅱 Variant B")
            if b:
                st.markdown(b.get("response", ""))
                st.caption(f"query_id `{b.get('query_id','')}`")
            else:
                st.caption("Not run yet.")
        st.caption(
            "RAGAS faithfulness scores populate ~10-15s after each run "
            "(background eval). Click 'Show winner' once you have ≥10 samples."
        )

    w = st.session_state["pl_last_winner"]
    if w:
        st.markdown("---")
        st.subheader("A/B Winner status")
        if w.get("winner"):
            st.success(f"Production winner: variant {w['winner']}")
        else:
            st.info(
                f"Not enough signal yet — samples: {w.get('samples', 0)}, "
                f"Δfaithfulness: {w.get('delta_faithfulness', 0):.4f} "
                "(need ≥10 samples and Δ ≥ 0.02)"
            )
        st.json(w)
