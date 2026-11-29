import streamlit as st

LIGHT_CSS = """
<style>
    [data-testid="stAppViewContainer"],
    [data-testid="stAppViewContainer"] > .main,
    [data-testid="stHeader"],
    [data-testid="stBottom"],
    [data-testid="stBottom"] > div,
    [data-testid="stBottomBlockContainer"] {
        background-color: #F8FAFC !important;
        color: #0F172A !important;
    }
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div {
        background-color: #FFFFFF !important;
        border-right: 1px solid #E2E8F0 !important;
        color: #0F172A !important;
    }
    [data-testid="stChatInput"],
    [data-testid="stChatInput"] > div,
    [data-testid="stChatInput"] textarea {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border-color: #94A3B8 !important;
    }
    [data-testid="stChatInput"] textarea::placeholder {
        color: #475569 !important;
        opacity: 1 !important;
    }
    [data-testid="stChatInput"] button {
        color: #0F172A !important;
    }

    /* Frameless bold '+' trigger: black in Light mode */
    [data-testid="stPopover"] > button,
    [data-testid="stPopover"] > button:hover,
    [data-testid="stPopover"] > button:focus,
    [data-testid="stPopover"] > button:active {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
        padding: 0.1rem 0.25rem !important;
        min-height: unset !important;
        width: auto !important;
        color: #0F172A !important;
        font-weight: 800 !important;
        font-size: 1.5rem !important;
        line-height: 1 !important;
    }
    [data-testid="stPopover"] > button span,
    [data-testid="stPopover"] > button p,
    [data-testid="stPopover"] > button div {
        color: #0F172A !important;
        font-weight: 800 !important;
        font-size: 1.5rem !important;
        line-height: 1 !important;
    }
    [data-testid="stPopover"] > button svg[data-testid="stIconMaterial"],
    [data-testid="stPopover"] > button > div > svg:last-child {
        display: none !important;
    }
    [data-testid="stPopoverBody"] {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border: 1px solid #CBD5E1 !important;
    }

    [data-testid="stFileUploaderDropzone"] {
        background-color: #F1F5F9 !important;
        border: 1px dashed #94A3B8 !important;
        color: #0F172A !important;
        padding: 0.45rem 0.65rem !important;
    }
    [data-testid="stFileUploaderDropzone"] button {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border: 1px solid #CBD5E1 !important;
    }
    [data-testid="stFileUploader"] small,
    [data-testid="stFileUploaderDropzone"] small {
        display: none !important;
    }
    [data-testid="stExpander"] details,
    [data-testid="stExpander"] summary {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border-color: #E2E8F0 !important;
        border-radius: 10px !important;
    }
    [data-testid="stChatMessage"] {
        background-color: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 10px !important;
        color: #0F172A !important;
    }
    .stMarkdown, .stMarkdown p, .stMarkdown span, .stMarkdown li,
    [data-testid="stWidgetLabel"] p, label, h1, h2, h3, h4, summary {
        color: #0F172A !important;
    }
</style>
"""

DARK_CSS = """
<style>
    [data-testid="stAppViewContainer"],
    [data-testid="stAppViewContainer"] > .main,
    [data-testid="stHeader"],
    [data-testid="stBottom"],
    [data-testid="stBottom"] > div,
    [data-testid="stBottomBlockContainer"] {
        background-color: #0E1117 !important;
        color: #F8FAFC !important;
    }
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div {
        background-color: #161B22 !important;
        border-right: 1px solid #30363D !important;
        color: #F8FAFC !important;
    }
    [data-testid="stChatInput"],
    [data-testid="stChatInput"] > div,
    [data-testid="stChatInput"] textarea {
        background-color: #161B22 !important;
        color: #F8FAFC !important;
        border-color: #484F58 !important;
    }
    [data-testid="stChatInput"] textarea::placeholder {
        color: #94A3B8 !important;
        opacity: 1 !important;
    }
    [data-testid="stChatInput"] button {
        color: #F8FAFC !important;
    }

    /* Frameless bold '+' trigger: white in Dark mode */
    [data-testid="stPopover"] > button,
    [data-testid="stPopover"] > button:hover,
    [data-testid="stPopover"] > button:focus,
    [data-testid="stPopover"] > button:active {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
        padding: 0.1rem 0.25rem !important;
        min-height: unset !important;
        width: auto !important;
        color: #F8FAFC !important;
        font-weight: 800 !important;
        font-size: 1.5rem !important;
        line-height: 1 !important;
    }
    [data-testid="stPopover"] > button span,
    [data-testid="stPopover"] > button p,
    [data-testid="stPopover"] > button div {
        color: #F8FAFC !important;
        font-weight: 800 !important;
        font-size: 1.5rem !important;
        line-height: 1 !important;
    }
    [data-testid="stPopover"] > button svg[data-testid="stIconMaterial"],
    [data-testid="stPopover"] > button > div > svg:last-child {
        display: none !important;
    }
    [data-testid="stPopoverBody"] {
        background-color: #161B22 !important;
        color: #F8FAFC !important;
        border: 1px solid #484F58 !important;
    }

    [data-testid="stFileUploaderDropzone"] {
        background-color: #161B22 !important;
        border: 1px dashed #484F58 !important;
        color: #F8FAFC !important;
        padding: 0.45rem 0.65rem !important;
    }
    [data-testid="stFileUploaderDropzone"] button {
        background-color: #21262D !important;
        color: #F8FAFC !important;
        border: 1px solid #484F58 !important;
    }
    [data-testid="stFileUploader"] small,
    [data-testid="stFileUploaderDropzone"] small {
        display: none !important;
    }
    [data-testid="stExpander"] details,
    [data-testid="stExpander"] summary {
        background-color: #161B22 !important;
        color: #F8FAFC !important;
        border-color: #30363D !important;
        border-radius: 10px !important;
    }
    [data-testid="stChatMessage"] {
        background-color: #161B22 !important;
        border: 1px solid #30363D !important;
        border-radius: 10px !important;
        color: #F8FAFC !important;
    }
    .stMarkdown, .stMarkdown p, .stMarkdown span, .stMarkdown li,
    [data-testid="stWidgetLabel"] p, label, h1, h2, h3, h4, summary {
        color: #F8FAFC !important;
    }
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