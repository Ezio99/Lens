import uuid

import streamlit as st

from api_client import stream_query
from utils import clean_narrative

def _confidence_chip(score: float) -> str:
    if score >= 0.8:
        return f"🟢 {score:.0%} confidence"
    if score >= 0.5:
        return f"🟡 {score:.0%} confidence"
    return f"🔴 {score:.0%} confidence"


def render() -> None:
    st.header("Ask")
    st.caption("Ask anything about the Olist e-commerce dataset.")

    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            content = msg["content"]
            st.markdown(clean_narrative(content) if msg["role"] == "assistant" else content)
            if msg["role"] == "assistant" and not msg.get("error") and msg.get("confidence") is not None:
                st.caption(_confidence_chip(msg["confidence"]))

    question = st.chat_input("e.g. What are the top 5 product categories by revenue?")

    if question:
        with st.chat_message("user"):
            st.markdown(question)
        st.session_state.messages.append({"role": "user", "content": question})

        with st.chat_message("assistant"):
            placeholder = st.empty()
            accumulated = ""
            confidence = 0.0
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
                st.caption(_confidence_chip(confidence))

        st.session_state.messages.append({
            "role": "assistant",
            "content": accumulated,
            "confidence": confidence,
            "error": error,
        })

    if st.session_state.messages:
        if st.button("Clear conversation", use_container_width=False):
            st.session_state.messages = []
            st.session_state.session_id = str(uuid.uuid4())
            st.rerun()
