"""
app.py
------
DocSage Streamlit frontend.

Entry point for Streamlit Community Cloud and local runs.
Run with: streamlit run app.py
"""

import os

os.environ["TRANSFORMERS_NO_TORCHVISION"] = "1"

import hashlib
import logging
import time
from typing import Any, Dict, List

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

if not os.environ.get("GROQ_API_KEY"):
    st.error(
        "GROQ_API_KEY environment variable is not set. "
        "Add it to your .env file (local) or Streamlit Cloud Secrets."
    )
    st.stop()

from src.generation.generate import REFUSAL_PHRASE, generate_answer
from src.ingestion.session_doc import (
    MAX_PDF_BYTES,
    MAX_PDF_PAGES,
    SessionDocIndex,
    build_multi_session_index,
    search_session_index,
)
from src.retrieval.search import search_documents
from src.ui.theme import apply_theme, render_theme_toggle

logging.basicConfig(level=logging.WARNING)

st.set_page_config(
    page_title="DocSage — Documentation Assistant",
    page_icon="📚",
    layout="centered",
)
apply_theme()

if "uploader_version" not in st.session_state:
    st.session_state["uploader_version"] = 0


@st.cache_resource
def _get_agent_runner():
    from src.agent.graph import run_agent
    return run_agent


def _format_sources(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    sources: List[Dict[str, Any]] = []
    for c in chunks:
        doc_name = c.get("source") or c.get("source_doc") or "unknown"
        page_num = c.get("page", c.get("page_number", "?"))
        key = (doc_name, page_num)
        if key not in seen:
            seen.add(key)
            sources.append({"source_doc": doc_name, "page_number": page_num})
    return sources


def _retrieve_chunks(
    query: str,
    top_k: int,
    session_doc: SessionDocIndex | None,
) -> List[Dict[str, Any]]:
    if session_doc is not None:
        return search_session_index(session_doc, query, top_k=top_k)
    return search_documents(query, top_k=top_k)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("⚙️ Settings")
    agent_mode = st.toggle(
        "Agent Mode",
        value=False,
        help=(
            "When enabled, a LangGraph ReAct agent uses tools over the active documents "
            "(uploaded PDFs if provided, otherwise default AWS docs). "
            "When disabled, runs Direct RAG directly (faster)."
        ),
    )
    top_k = st.slider(
        "Context chunks (top_k)",
        min_value=1,
        max_value=5,
        value=3,
        help="How many document chunks to retrieve and pass to the model.",
    )

    st.divider()
    st.markdown("**Mode:** " + ("🤖 Agent" if agent_mode else "📄 Direct RAG"))
    st.divider()
    st.markdown(
        "**DocSage** answers questions strictly from the active documentation "
        "(your uploaded PDF(s) or the indexed AWS docs) and cites sources."
    )
    st.markdown(
        "Built with: Groq · LangGraph · Chroma · BM25 · Cross-Encoder\n\n"
        "[Live Demo](https://docsage-xbhme6oh5664stmyvl8rur.streamlit.app)"
    )

# ---------------------------------------------------------------------------
# Main Header: Title on left, Theme Toggle + PDF Uploader on top right
# ---------------------------------------------------------------------------
header_left, header_right = st.columns([4.6, 3.4], gap="medium")
active_session_doc: SessionDocIndex | None = st.session_state.get("session_doc")

with header_left:
    st.markdown("## 📚 DocSage")
    if active_session_doc is not None:
        st.caption(
            f"Scoped strictly to **{active_session_doc.label}**. "
            "Answers only from these uploaded files and refuses outside topics."
        )
    else:
        st.caption("Ask questions about AWS documentation. Sources and page numbers included.")

with header_right:
    _, toggle_col = st.columns([1.4, 1.0])
    with toggle_col:
        render_theme_toggle()

    with st.expander("🧪 Try Your Own PDFs", expanded=active_session_doc is not None):
        st.caption(
            "Hiring or testing? Upload PDF(s) "
            f"(≤ {MAX_PDF_PAGES} pages & ≤ {MAX_PDF_BYTES // (1024 * 1024)} MB each) "
            "to test strict grounding & citations."
        )
        uploader_key = f"recruiter_pdf_uploader_{st.session_state['uploader_version']}"
        uploaded_pdfs = st.file_uploader(
            "Select PDF file(s)",
            type=["pdf"],
            accept_multiple_files=True,
            key=uploader_key,
        )

        if uploaded_pdfs:
            file_tuples = [(f.getvalue(), f.name) for f in uploaded_pdfs]
            digest = hashlib.sha256()
            for raw_bytes, fname in file_tuples:
                digest.update(fname.encode("utf-8"))
                digest.update(b"\x00")
                digest.update(raw_bytes)
                digest.update(b"\x01")
            batch_hash = digest.hexdigest()

            if st.session_state.get("uploaded_pdf_hash") != batch_hash:
                try:
                    with st.spinner("Indexing uploaded PDF(s) in memory..."):
                        idx = build_multi_session_index(file_tuples)
                    st.session_state["session_doc"] = idx
                    st.session_state["uploaded_pdf_hash"] = batch_hash
                    st.session_state["messages"] = []
                    st.success(
                        f"Scoped to {idx.label} ({idx.total_pages}p, {len(idx.chunks)} chunks)"
                    )
                except ValueError as exc:
                    st.error(str(exc))

        active_session_doc = st.session_state.get("session_doc")
        if active_session_doc is not None:
            st.caption(f"Active scope: **{active_session_doc.label}** only")
            if st.button("Reset to default AWS docs", use_container_width=True):
                st.session_state.pop("session_doc", None)
                st.session_state.pop("uploaded_pdf_hash", None)
                st.session_state["uploader_version"] += 1
                st.session_state["messages"] = []
                st.rerun()

# ---------------------------------------------------------------------------
# Chat interface
# ---------------------------------------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg.get("refused"):
            st.warning("⚠️ " + REFUSAL_PHRASE, icon="🚫")
        else:
            st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander(f"📎 Sources ({len(msg['sources'])})"):
                for src in msg["sources"]:
                    st.markdown(f"- **{src['source_doc']}** — page {src['page_number']}")
        if msg.get("latency_ms"):
            st.caption(f"⏱ {msg['latency_ms']:.0f} ms")

active_doc_for_input: SessionDocIndex | None = st.session_state.get("session_doc")
input_placeholder = (
    f"Ask something from {active_doc_for_input.label}..."
    if active_doc_for_input is not None
    else "Ask something about AWS..."
)

if prompt := st.chat_input(input_placeholder):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    session_doc: SessionDocIndex | None = st.session_state.get("session_doc")

    with st.chat_message("assistant"):
        with st.spinner("Searching documentation..."):
            start = time.perf_counter()
            chunks = _retrieve_chunks(prompt, top_k=top_k, session_doc=session_doc)

            if agent_mode:
                run_agent_fn = _get_agent_runner()
                answer_text = run_agent_fn(prompt, session_doc=session_doc)
                sources = _format_sources(chunks)
                refused = REFUSAL_PHRASE.lower() in answer_text.lower()
            else:
                if not chunks:
                    answer_text = REFUSAL_PHRASE
                    sources = []
                    refused = True
                else:
                    result = generate_answer(prompt, chunks)
                    answer_text = result["answer"]
                    sources = result["sources"] or _format_sources(chunks)
                    refused = bool(result["refused"])

            elapsed_ms = (time.perf_counter() - start) * 1000

        if refused:
            st.warning("⚠️ " + REFUSAL_PHRASE, icon="🚫")
        else:
            st.markdown(answer_text)

        if sources and not refused:
            with st.expander(f"📎 Sources ({len(sources)})"):
                for src in sources:
                    st.markdown(f"- **{src['source_doc']}** — page {src['page_number']}")

        scope_label = session_doc.label if session_doc is not None else "AWS docs"
        st.caption(
            f"⏱ {elapsed_ms:.0f} ms · "
            f"{'Agent mode' if agent_mode else 'Direct RAG'} · "
            f"{scope_label} · top_k={top_k}"
        )

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer_text,
        "sources": [] if refused else sources,
        "refused": refused,
        "latency_ms": elapsed_ms,
    })