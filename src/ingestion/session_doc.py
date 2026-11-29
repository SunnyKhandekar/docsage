import re
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

import fitz  # PyMuPDF
import numpy as np
from rank_bm25 import BM25Okapi

from src.embeddings.embed import embed_texts
from src.retrieval.rerank import rerank

MAX_PDF_BYTES = 15 * 1024 * 1024  # 15 MB per file guard
MAX_PDF_PAGES = 15  # 15 pages per file guard


@dataclass
class SessionDocIndex:
    filenames: List[str]
    total_pages: int
    chunks: List[Dict[str, Any]]
    bm25: BM25Okapi
    embeddings: np.ndarray  # shape: (N, dim), L2-normalized

    @property
    def label(self) -> str:
        if not self.filenames:
            return "Uploaded PDFs"
        if len(self.filenames) == 1:
            return self.filenames[0]
        return f"{len(self.filenames)} PDFs ({', '.join(self.filenames)})"


def _tokenize(text: str) -> List[str]:
    return re.findall(r"\w+", text.lower())


def _chunk_pages(
    pages: List[Tuple[int, str]],
    filename: str,
    chunk_size: int = 900,
    overlap: int = 180,
) -> List[Dict[str, Any]]:
    chunks: List[Dict[str, Any]] = []
    step = max(1, chunk_size - overlap)
    for page_num, text in pages:
        cleaned = " ".join(text.split())
        if not cleaned:
            continue
        for idx, start in enumerate(range(0, len(cleaned), step)):
            piece = cleaned[start : start + chunk_size].strip()
            if len(piece) < 40:
                continue
            chunk_id = f"{filename}_p{page_num}_c{idx}"
            chunks.append({
                "id": chunk_id,
                "chunk_id": chunk_id,
                "text": piece,
                "source": filename,
                "source_doc": filename,
                "page": page_num,
                "page_number": page_num,
                "chunk_type": "text",
            })
    return chunks


def _extract_pdf_chunks(file_bytes: bytes, filename: str) -> Tuple[int, List[Dict[str, Any]]]:
    if len(file_bytes) > MAX_PDF_BYTES:
        raise ValueError(
            f"'{filename}' exceeds {MAX_PDF_BYTES // (1024 * 1024)} MB limit."
        )

    doc = fitz.open(stream=file_bytes, filetype="pdf")
    try:
        page_count = len(doc)
        if page_count == 0:
            raise ValueError(f"'{filename}' has no readable pages.")
        if page_count > MAX_PDF_PAGES:
            raise ValueError(
                f"'{filename}' has {page_count} pages (max {MAX_PDF_PAGES} pages per file)."
            )
        pages = [(i + 1, doc[i].get_text("text")) for i in range(page_count)]
    finally:
        doc.close()

    chunks = _chunk_pages(pages, filename)
    if not chunks:
        raise ValueError(
            f"No extractable text found in '{filename}' (scanned images without OCR are not supported)."
        )
    return page_count, chunks


def build_multi_session_index(files: List[Tuple[bytes, str]]) -> SessionDocIndex:
    if not files:
        raise ValueError("No PDF files provided.")

    filenames: List[str] = []
    total_pages = 0
    all_chunks: List[Dict[str, Any]] = []

    for file_bytes, filename in files:
        page_count, chunks = _extract_pdf_chunks(file_bytes, filename)
        filenames.append(filename)
        total_pages += page_count
        all_chunks.extend(chunks)

    tokenized = [_tokenize(c["text"]) for c in all_chunks]
    bm25 = BM25Okapi(tokenized)

    vecs = np.asarray(embed_texts([c["text"] for c in all_chunks]), dtype=np.float32)
    norms = np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12
    vecs = vecs / norms

    return SessionDocIndex(
        filenames=filenames,
        total_pages=total_pages,
        chunks=all_chunks,
        bm25=bm25,
        embeddings=vecs,
    )


def build_session_index(file_bytes: bytes, filename: str) -> SessionDocIndex:
    return build_multi_session_index([(file_bytes, filename)])


def search_session_index(
    index: SessionDocIndex,
    query: str,
    top_k: int = 3,
) -> List[Dict[str, Any]]:
    if not index.chunks:
        return []

    q_vec = np.asarray(embed_texts([query])[0], dtype=np.float32)
    q_vec = q_vec / (np.linalg.norm(q_vec) + 1e-12)
    dense_scores = index.embeddings @ q_vec

    bm25_scores = np.asarray(index.bm25.get_scores(_tokenize(query)), dtype=np.float32)

    k_rrf = 60
    dense_order = np.argsort(-dense_scores)
    sparse_order = np.argsort(-bm25_scores)

    rrf: Dict[int, float] = {}
    for rank, doc_idx in enumerate(dense_order):
        rrf[int(doc_idx)] = rrf.get(int(doc_idx), 0.0) + 1.0 / (k_rrf + rank + 1)
    for rank, doc_idx in enumerate(sparse_order):
        rrf[int(doc_idx)] = rrf.get(int(doc_idx), 0.0) + 1.0 / (k_rrf + rank + 1)

    candidate_limit = min(len(index.chunks), max(top_k * 4, 12))
    candidate_indices = sorted(rrf.keys(), key=lambda i: rrf[i], reverse=True)[:candidate_limit]

    candidates: List[Dict[str, Any]] = []
    for idx in candidate_indices:
        item = dict(index.chunks[idx])
        item["rrf_score"] = round(float(rrf[idx]), 4)
        item["score"] = item["rrf_score"]
        candidates.append(item)

    return rerank(query, candidates, top_k=top_k)