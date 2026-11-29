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
    Renders a compact '+' popover right next to the chat input flow so users
    can upload PDFs or reset to default AWS docs without scrolling back to
    the top of long responses.
    """
    error_key = f"{key_prefix}_error"
    status_key = f"{key_prefix}_status"

    col_plus, col_info, col_reset = st.columns([0.11, 0.67, 0.22], vertical_alignment="center")

    with col_plus:
        with st.popover("+", help="Upload PDF(s) or reset to AWS docs", use_container_width=True):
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

    with col_info:
        if active_label:
            st.caption(f"Scoped to **{active_label}** (uploaded PDFs only)")
        else:
            st.caption("Default AWS docs · Click **+** to upload PDFs")

    with col_reset:
        if active_label:
            if st.button("Reset AWS", key=f"{key_prefix}_reset_btn", use_container_width=True):
                st.session_state[error_key] = None
                st.session_state[status_key] = None
                on_reset()