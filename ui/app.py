import streamlit as st

from api_client import health_check
from views import ask, discover

st.set_page_config(
    page_title="Lens",
    page_icon="🔎",
    layout="centered",
    initial_sidebar_state="auto",
)

with st.sidebar:
    st.title("🔎 Lens")
    st.caption("Proactive analytics for Olist")
    st.divider()

    page = st.radio(
        "Navigation",
        options=["Ask", "Discover"],
        label_visibility="collapsed",
    )

    st.divider()

    if health_check():
        st.success("API connected", icon="🟢")
    else:
        st.error("API unreachable", icon="🔴")

if page == "Ask":
    ask.render()
elif page == "Discover":
    discover.render()
