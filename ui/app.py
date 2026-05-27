import streamlit as st

from api_client import health_check
from views import ask, discover

st.set_page_config(
    page_title="Lens",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
/* ── Typography ─────────────────────────────────────────── */
html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

/* ── Sidebar ─────────────────────────────────────────────── */
section[data-testid="stSidebar"] {
    background-color: #0F172A;
    border-right: 1px solid #1E293B;
}
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] small,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] label {
    color: #94A3B8 !important;
}
section[data-testid="stSidebar"] hr {
    border-color: #1E293B;
    margin: 0.75rem 0;
}
/* Radio nav items */
section[data-testid="stSidebar"] [data-testid="stRadio"] label {
    color: #CBD5E1 !important;
    font-size: 0.95rem !important;
    padding: 6px 4px !important;
}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    color: #F8FAFC !important;
}

/* ── Main content area ───────────────────────────────────── */
.main .block-container {
    padding-top: 2rem;
    padding-left: 2.5rem;
    padding-right: 2.5rem;
    max-width: 1200px;
}

/* ── Buttons ─────────────────────────────────────────────── */
.stButton button {
    border-radius: 8px !important;
    font-weight: 500 !important;
    transition: all 0.15s ease !important;
}
[data-testid="baseButton-primary"] {
    background: #3B82F6 !important;
    border: none !important;
}
[data-testid="baseButton-primary"]:hover {
    background: #2563EB !important;
    border: none !important;
    box-shadow: 0 4px 12px rgba(59, 130, 246, 0.35) !important;
}
[data-testid="baseButton-secondary"] {
    border-color: #E2E8F0 !important;
    color: #334155 !important;
}
[data-testid="baseButton-secondary"]:hover {
    background: #F8FAFC !important;
    border-color: #CBD5E1 !important;
}

/* ── Insight cards ───────────────────────────────────────── */
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 14px !important;
    border-color: #E2E8F0 !important;
    transition: box-shadow 0.2s ease, transform 0.15s ease !important;
    height: 100%;
}
[data-testid="stVerticalBlockBorderWrapper"]:hover {
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.09) !important;
    transform: translateY(-2px) !important;
}

/* ── Chat messages ───────────────────────────────────────── */
[data-testid="stChatMessageContent"] p {
    font-size: 0.95rem;
    line-height: 1.7;
}
[data-testid="stChatInput"] textarea {
    border-radius: 12px !important;
}

/* ── Dividers ────────────────────────────────────────────── */
hr {
    border-color: #F1F5F9;
}

/* ── Page headers ────────────────────────────────────────── */
h1, h2, h3 {
    font-weight: 700;
    letter-spacing: -0.02em;
}
</style>
""",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown(
        "<h2 style='color:#F8FAFC;font-size:1.4rem;margin:0.25rem 0 0.1rem'>🔎 Lens</h2>"
        "<p style='color:#475569;font-size:0.78rem;margin:0 0 0.5rem'>Proactive analytics · Olist dataset</p>",
        unsafe_allow_html=True,
    )
    st.divider()

    page = st.radio(
        "Navigation",
        options=["Ask", "Discover"],
        label_visibility="collapsed",
    )

    st.divider()

    if health_check():
        st.markdown(
            "<div style='display:flex;align-items:center;gap:6px;padding:6px 0'>"
            "<span style='width:8px;height:8px;border-radius:50%;background:#22C55E;display:inline-block'></span>"
            "<span style='color:#94A3B8;font-size:0.8rem'>API connected</span>"
            "</div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            "<div style='display:flex;align-items:center;gap:6px;padding:6px 0'>"
            "<span style='width:8px;height:8px;border-radius:50%;background:#EF4444;display:inline-block'></span>"
            "<span style='color:#94A3B8;font-size:0.8rem'>API unreachable</span>"
            "</div>",
            unsafe_allow_html=True,
        )

    # st.markdown(
    #     "<p style='color:#334155;font-size:0.72rem;position:absolute;bottom:1.5rem'>"
    #     "~100k orders · 9 tables · GPT-4o</p>",
    #     unsafe_allow_html=True,
    # )

if page == "Ask":
    ask.render()
elif page == "Discover":
    discover.render()
