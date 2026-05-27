import time

import streamlit as st

from api_client import get_explorer_status, get_insights, trigger_explore
from utils import clean_narrative


def _confidence_badge(confidence: float) -> str:
    pct = f"{confidence:.0%}"
    if confidence >= 0.8:
        return f"<span style='color:#22C55E;font-size:0.78rem;font-weight:700'>✓ {pct}</span>"
    if confidence >= 0.5:
        return f"<span style='color:#EAB308;font-size:0.78rem;font-weight:700'>~ {pct}</span>"
    return f"<span style='color:#EF4444;font-size:0.78rem;font-weight:700'>! {pct}</span>"


def _verdict_badge(verdict: str) -> str:
    if verdict == "confirmed":
        return (
            "<span style='border:1.5px solid #22C55E;color:#22C55E;padding:2px 10px;"
            "border-radius:20px;font-size:0.75rem;font-weight:600'>✓ Confirmed</span>"
        )
    if verdict == "refuted":
        return (
            "<span style='border:1.5px solid #EF4444;color:#EF4444;padding:2px 10px;"
            "border-radius:20px;font-size:0.75rem;font-weight:600'>✗ Not supported</span>"
        )
    return (
        "<span style='border:1.5px solid #EAB308;color:#EAB308;padding:2px 10px;"
        "border-radius:20px;font-size:0.75rem;font-weight:600'>~ Mixed</span>"
    )


def render() -> None:
    is_running = st.session_state.get("explorer_queued", False)

    header_col, btn_col = st.columns([7, 1])
    with header_col:
        st.markdown(
            "<h2 style='margin-bottom:0.15rem'>Discover</h2>"
            "<p style='color:#64748B;font-size:0.9rem;margin-top:0;margin-bottom:1.25rem'>"
            "Insights autonomously surfaced by the Explorer Agent.</p>",
            unsafe_allow_html=True,
        )
    with btn_col:
        st.markdown("<div style='padding-top:0.6rem'>", unsafe_allow_html=True)
        if st.button(
            "Running…" if is_running else "Run Explorer",
            type="primary",
            disabled=is_running,
            use_container_width=True,
        ):
            with st.spinner("Queuing..."):
                status = trigger_explore()
            if status == "queued":
                st.session_state.explorer_queued = True
                st.rerun()
            elif status == "running":
                st.toast("Explorer is already running.", icon="⏳")
            else:
                st.toast("Could not reach the API.", icon="⚠️")
        st.markdown("</div>", unsafe_allow_html=True)

    if is_running:
        st.info(
            "🔍 Explorer is running — generating hypotheses, querying the data, and evaluating insights. "
            "This takes around 2–3 minutes.",
        )

    insights = get_insights(limit=20)

    if not insights:
        st.divider()
        st.markdown(
            "<div style='text-align:center;padding:5rem 0'>"
            "<div style='font-size:3rem;margin-bottom:0.75rem'>🔍</div>"
            "<h3 style='margin-bottom:0.25rem'>No insights yet</h3>"
            "<p style='font-size:0.88rem;opacity:0.6;margin:0'>"
            "Click <b>Run Explorer</b> to let the agent discover patterns in the data.</p>"
            "</div>",
            unsafe_allow_html=True,
        )
    else:
        st.caption(f"{len(insights)} insight{'s' if len(insights) != 1 else ''} discovered")
        st.divider()

        for row_start in range(0, len(insights), 2):
            cols = st.columns(2, gap="medium")
            for col_idx, insight in enumerate(insights[row_start : row_start + 2]):
                with cols[col_idx]:
                    _render_card(insight, row_start + col_idx + 1)
            st.markdown("<div style='margin-bottom:0.25rem'></div>", unsafe_allow_html=True)

    # Polling loop — sleep then rerun while explorer is running
    if is_running:
        time.sleep(4)
        if not get_explorer_status():
            st.session_state.explorer_queued = False
            st.toast("Explorer run complete — new insights added.", icon="✅")
        st.rerun()


def _render_card(insight: dict, n: int) -> None:
    confidence = insight.get("confidence", 0.0)
    verdict = insight.get("verdict", "confirmed")
    raw_ts = insight.get("created_at", "")
    created_at = raw_ts[:16].replace("T", " ") if raw_ts else ""

    with st.container(border=True):
        title_col, badge_col = st.columns([4, 1])
        with title_col:
            st.markdown(f"**#{n} — {insight.get('title', 'Untitled')}**")
        with badge_col:
            st.markdown(
                f"<div style='text-align:right;padding-top:4px'>{_confidence_badge(confidence)}</div>",
                unsafe_allow_html=True,
            )

        st.markdown(
            f"{_verdict_badge(verdict)}",
            unsafe_allow_html=True,
        )
        st.markdown("<div style='margin-bottom:0.4rem'></div>", unsafe_allow_html=True)

        narrative = clean_narrative(insight.get("narrative", ""))
        lines = [ln for ln in narrative.split("\n") if ln.strip()]
        if len(lines) > 3:
            st.markdown("\n".join(lines[:3]) + "…")
            with st.expander("Read more"):
                st.markdown(narrative)
        else:
            st.markdown(narrative)

        st.caption(f"🕐 {created_at}")
