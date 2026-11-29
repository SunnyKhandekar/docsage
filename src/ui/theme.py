import streamlit as st

SIDEBAR_LAYOUT_CSS = """
    [data-testid="stSidebar"] {
        min-width: 290px !important;
        max-width: 290px !important;
        width: 290px !important;
    }
    [data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        padding: 1.1rem 1rem 1rem 1rem !important;
    }
    [data-testid="stSidebar"] h1 {
        font-size: 1.35rem !important;
        margin-bottom: 0.5rem !important;
    }
    [data-testid="stSidebar"] hr {
        margin: 0.65rem 0 !important;
    }
    [data-testid="stSidebar"] .stMarkdown p {
        font-size: 0.86rem !important;
        line-height: 1.4 !important;
        margin-bottom: 0.45rem !important;
    }
"""

LIGHT_CSS = f"""
<style>
    {SIDEBAR_LAYOUT_CSS}
    [data-testid="stAppViewContainer"],
    [data-testid="stAppViewContainer"] > .main,
    [data-testid="stHeader"],
    [data-testid="stBottom"],
    [data-testid="stBottom"] > div,
    [data-testid="stBottomBlockContainer"] {{
        background-color: #F8FAFC !important;
        color: #0F172A !important;
    }}
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div {{
        background-color: #FFFFFF !important;
        border-right: 1px solid #E2E8F0 !important;
        color: #0F172A !important;
    }}
    [data-testid="stChatInput"],
    [data-testid="stChatInput"] > div,
    [data-testid="stChatInput"] textarea {{
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border-color: #94A3B8 !important;
    }}
    [data-testid="stChatInput"] textarea::placeholder {{
        color: #475569 !important;
        opacity: 1 !important;
    }}
    [data-testid="stChatInput"] button {{
        color: #0F172A !important;
    }}
    .stButton > button,
    [data-testid="stBaseButton-secondary"] {{
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border: 1px solid #CBD5E1 !important;
        border-radius: 8px !important;
    }}
    .stButton > button:hover,
    [data-testid="stBaseButton-secondary"]:hover {{
        background-color: #F1F5F9 !important;
        color: #0F172A !important;
        border-color: #94A3B8 !important;
    }}
    [data-testid="stExpander"] details,
    [data-testid="stExpander"] summary {{
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border-color: #E2E8F0 !important;
        border-radius: 10px !important;
    }}
    [data-testid="stChatMessage"] {{
        background-color: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 10px !important;
        color: #0F172A !important;
    }}
    .stMarkdown, .stMarkdown p, .stMarkdown span, .stMarkdown li,
    [data-testid="stWidgetLabel"] p, label, h1, h2, h3, h4, summary {{
        color: #0F172A !important;
    }}
</style>
"""

DARK_CSS = f"""
<style>
    {SIDEBAR_LAYOUT_CSS}
    [data-testid="stAppViewContainer"],
    [data-testid="stAppViewContainer"] > .main,
    [data-testid="stHeader"],
    [data-testid="stBottom"],
    [data-testid="stBottom"] > div,
    [data-testid="stBottomBlockContainer"] {{
        background-color: #0E1117 !important;
        color: #F8FAFC !important;
    }}
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div {{
        background-color: #161B22 !important;
        border-right: 1px solid #30363D !important;
        color: #F8FAFC !important;
    }}
    [data-testid="stChatInput"],
    [data-testid="stChatInput"] > div,
    [data-testid="stChatInput"] textarea {{
        background-color: #161B22 !important;
        color: #F8FAFC !important;
        border-color: #484F58 !important;
    }}
    [data-testid="stChatInput"] textarea::placeholder {{
        color: #94A3B8 !important;
        opacity: 1 !important;
    }}
    [data-testid="stChatInput"] button {{
        color: #F8FAFC !important;
    }}
    .stButton > button,
    [data-testid="stBaseButton-secondary"] {{
        background-color: #21262D !important;
        color: #F8FAFC !important;
        border: 1px solid #484F58 !important;
        border-radius: 8px !important;
    }}
    .stButton > button:hover,
    [data-testid="stBaseButton-secondary"]:hover {{
        background-color: #30363D !important;
        color: #FFFFFF !important;
        border-color: #8B949E !important;
    }}
    [data-testid="stExpander"] details,
    [data-testid="stExpander"] summary {{
        background-color: #161B22 !important;
        color: #F8FAFC !important;
        border-color: #30363D !important;
        border-radius: 10px !important;
    }}
    [data-testid="stChatMessage"] {{
        background-color: #161B22 !important;
        border: 1px solid #30363D !important;
        border-radius: 10px !important;
        color: #F8FAFC !important;
    }}
    .stMarkdown, .stMarkdown p, .stMarkdown span, .stMarkdown li,
    [data-testid="stWidgetLabel"] p, label, h1, h2, h3, h4, summary {{
        color: #F8FAFC !important;
    }}
</style>
"""


def apply_theme() -> str:
    if "theme" not in st.session_state:
        st.session_state["theme"] = "Dark"
    is_light = st.session_state["theme"] == "Light"
    st.markdown(LIGHT_CSS if is_light else DARK_CSS, unsafe_allow_html=True)
    return st.session_state["theme"]


def render_theme_toggle() -> str:
    if "theme" not in st.session_state:
        st.session_state["theme"] = "Dark"

    is_light = st.toggle(
        "☀️ Light",
        value=(st.session_state["theme"] == "Light"),
        key="light_mode_toggle",
    )
    st.session_state["theme"] = "Light" if is_light else "Dark"
    st.markdown(LIGHT_CSS if is_light else DARK_CSS, unsafe_allow_html=True)
    return st.session_state["theme"]