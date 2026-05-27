import uuid

import streamlit as st

from api_client import stream_query
from utils import clean_narrative

_EXAMPLES = [
    "What are the top 5 product categories by revenue?",
    "Which states have the longest average delivery times?",
    "How does review score correlate with delivery speed?",
    "Who are the top 10 sellers by order volume?",
]


def _confidence_chip(score: float) -> str:
    if score >= 0.8:
        return f"<span style='color:#22C55E;font-size:0.82rem;font-weight:700'>✓ {score:.0%} confidence</span>"
    if score >= 0.5:
        return f"<span style='color:#EAB308;font-size:0.82rem;font-weight:700'>~ {score:.0%} confidence</span>"
    return f"<span style='color:#EF4444;font-size:0.82rem;font-weight:700'>! {score:.0%} confidence</span>"


def _render_empty_state() -> None:
    st.markdown(
        "<div style='text-align:center;padding:2.5rem 0 1.5rem'>"
        "<div style='font-size:2.5rem;margin-bottom:0.75rem'>💬</div>"
        "<h3 style='color:#1E293B;margin-bottom:0.25rem'>Ask anything about Olist</h3>"
        "<p style='color:#94A3B8;font-size:0.9rem;margin-bottom:2rem'>"
        "Natural language questions answered with SQL-grounded insights</p>"
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='color:#64748B;font-size:0.82rem;font-weight:600;"
        "letter-spacing:0.06em;text-transform:uppercase;margin-bottom:0.5rem'>"
        "Try asking</p>",
        unsafe_allow_html=True,
    )
    cols = st.columns(2)
    for i, ex in enumerate(_EXAMPLES):
        if cols[i % 2].button(ex, key=f"ex_{i}", use_container_width=True):
            st.session_state.pending_question = ex
            st.rerun()


def render() -> None:
    st.markdown(
        "<h2 style='margin-bottom:0.15rem'>Ask</h2>"
        "<p style='color:#64748B;font-size:0.9rem;margin-top:0;margin-bottom:1.25rem'>"
        "Ask anything about the Olist e-commerce dataset.</p>",
        unsafe_allow_html=True,
    )

    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())

    # Pre-filled question from example buttons
    question: str | None = st.session_state.pop("pending_question", None)

    # Render conversation history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            content = msg["content"]
            st.markdown(clean_narrative(content) if msg["role"] == "assistant" else content)
            if msg["role"] == "assistant" and not msg.get("error") and msg.get("confidence") is not None:
                st.markdown(_confidence_chip(msg["confidence"]), unsafe_allow_html=True)

    # Empty state (only when no messages and no pending question)
    if not st.session_state.messages and question is None:
        _render_empty_state()

    # Chat input
    typed = st.chat_input("e.g. What are the top 5 product categories by revenue?")
    if typed:
        question = typed

    # Process question
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        st.session_state.messages.append({"role": "user", "content": question})

        with st.chat_message("assistant"):
            placeholder = st.empty()
            accumulated = ""
            confidence = None
            error = None

            for item in stream_query(question, session_id=st.session_state.session_id):
                if isinstance(item, dict):
                    confidence = item["confidence"]
                    error = item.get("error")
                else:
                    accumulated += item
                    placeholder.markdown(clean_narrative(accumulated) + "▌")

            placeholder.markdown(clean_narrative(accumulated) if accumulated else "")

            if error:
                st.error(error)
            elif accumulated and confidence is not None:
                st.markdown(_confidence_chip(confidence), unsafe_allow_html=True)

        st.session_state.messages.append({
            "role": "assistant",
            "content": accumulated,
            "confidence": confidence,
            "error": error,
        })

    # Clear button
    if st.session_state.messages:
        st.markdown("<div style='margin-top:0.75rem'>", unsafe_allow_html=True)
        if st.button("Clear conversation", use_container_width=False):
            st.session_state.messages = []
            st.session_state.session_id = str(uuid.uuid4())
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
