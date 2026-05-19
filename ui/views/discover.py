import streamlit as st

from api_client import get_insights, trigger_explore
from utils import clean_narrative


def render() -> None:
    st.header("Discover")
    st.caption("Insights autonomously surfaced by the Explorer Agent.")

    col1, col2 = st.columns([5, 1])
    with col2:
        if st.button("Run Explorer", type="primary", use_container_width=True):
            with st.spinner("Queuing..."):
                status = trigger_explore()
            if status == "queued":
                st.toast("Explorer run queued — check back soon.", icon="🔍")
            elif status == "running":
                st.toast("Explorer is already running.", icon="⏳")
            else:
                st.toast("Could not reach the API.", icon="⚠️")

    insights = get_insights(limit=20)

    if not insights:
        with col1:
            st.caption("No insights yet")
        st.divider()
        st.markdown(
            "<div style='text-align:center;padding:4rem 0;color:#888'>"
            "<div style='font-size:3rem'>🔍</div>"
            "<p style='margin-top:0.5rem'>No insights yet.</p>"
            "<p style='font-size:0.85rem'>Click <b>Run Explorer</b> to discover patterns in the data.</p>"
            "</div>",
            unsafe_allow_html=True,
        )
        return

    with col1:
        st.caption(f"{len(insights)} insight{'s' if len(insights) != 1 else ''}")

    st.divider()

    for i, insight in enumerate(insights, 1):
        _render_card(insight, i)


def _render_card(insight: dict, n: int) -> None:
    confidence = insight.get("confidence", 0.0)
    raw_ts = insight.get("created_at", "")
    created_at = raw_ts[:16].replace("T", " ") if raw_ts else ""

    if confidence >= 0.8:
        chip = f"🟢 {confidence:.0%}"
    elif confidence >= 0.5:
        chip = f"🟡 {confidence:.0%}"
    else:
        chip = f"🔴 {confidence:.0%}"

    with st.container(border=True):
        title_col, badge_col = st.columns([5, 1])
        with title_col:
            st.markdown(f"**#{n} — {insight.get('title', 'Untitled')}**")
        with badge_col:
            st.markdown(
                f"<div style='text-align:right;padding-top:4px'>{chip}</div>",
                unsafe_allow_html=True,
            )
        st.markdown(clean_narrative(insight.get("narrative", "")))
        st.caption(f"Discovered {created_at}")
