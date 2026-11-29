from __future__ import annotations

from typing import Callable, List, Optional, Tuple
import streamlit as st

from src.ingestion.session_doc import MAX_PDF_BYTES, MAX_PDF_PAGES


def render_pdf_popover_bar(
    on_ingest: Callable[[List[Tuple[bytes, str]]], Optional[str]],
    on_reset: Callable[[], None],
    active_label: Optional[str] = None,
    key_prefix: str = "chat_pdf_popover",
) -> None:
    """
    Renders a frameless bold '+' trigger right beside/above the chat input box
    so users can upload PDFs or reset to default AWS docs without scrolling up.
    """
    error_key = f"{key_prefix}_error"
    status_key = f"{key_prefix}_status"

    if active_label:
        col_plus, col_info, col_reset = st.columns([0.08, 0.68, 0.24], vertical_alignment="center")
    else:
        col_plus, col_spacer = st.columns([0.08, 0.92], vertical_alignment="center")
        col_info = None
        col_reset = None

    with col_plus:
        with st.popover("+", help="Upload PDF(s) or reset to AWS docs"):
            st.markdown("**Try Your Own PDFs**")
            st.caption(
                f"Upload PDF(s) (≤ {MAX_PDF_PAGES} pages & "
                f"≤ {MAX_PDF_BYTES // (1024 * 1024)} MB each) to test strict grounding & citations."
            )

            uploaded_pdfs = st.file_uploader(
                "Select PDF file(s)",
                type=["pdf"],
                accept_multiple_files=True,
                key=f"{key_prefix}_uploader",
                label_visibility="collapsed",
            )

            if st.button("Apply PDF(s)", key=f"{key_prefix}_apply", use_container_width=True):
                if not uploaded_pdfs:
                    st.session_state[status_key] = None
                    st.session_state[error_key] = "Please choose at least one PDF file first."
                else:
                    file_tuples = [(f.getvalue(), f.name) for f in uploaded_pdfs]
                    err = on_ingest(file_tuples)
                    if err:
                        st.session_state[status_key] = None
                        st.session_state[error_key] = err
                    else:
                        st.session_state[error_key] = None
                        st.session_state[status_key] = f"Scoped to {active_label or 'uploaded PDF(s)'}."
                        st.rerun()

            if st.session_state.get(status_key):
                st.success(st.session_state[status_key])
            if st.session_state.get(error_key):
                st.error(st.session_state[error_key])

    if col_info is not None and active_label:
        with col_info:
            st.caption(f"Scoped to **{active_label}** (uploaded PDFs only)")

    if col_reset is not None and active_label:
        with col_reset:
            if st.button("Reset AWS", key=f"{key_prefix}_reset_btn", use_container_width=True):
                st.session_state[error_key] = None
                st.session_state[status_key] = None
                on_reset()