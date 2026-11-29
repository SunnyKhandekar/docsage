"""
scripts/build_index.py
----------------------
Orchestrates the full ingestion pipeline: PDFs → searchable index.

Run this once before starting the API or Streamlit app.
After running, commit data/processed/ to Git for the HF Spaces deployment.

Pipeline per PDF:
  1. extract_pdf()    — text, tables, images from each page
  2. chunk_page()     — split text into 500-word overlapping chunks
  3. caption_image()  — Groq vision describes each extracted image
  4. embed_texts()    — sentence-transformers encodes all chunk texts
  5. add_chunks()     — store vectors + metadata in Chroma
  After all PDFs: build_bm25_index() — build keyword index over all chunks

Low-RAM strategy:
  Process one PDF at a time. Call gc.collect() between PDFs. Use small
  embedding batch sizes (EMBED_BATCH_SIZE=8 in config.py). Never load all
  PDFs into memory simultaneously.

Rate-limit strategy:
  Image captioning is throttled by a sliding-window rate limiter (guarantees
  no more than CAPTION_RPM_LIMIT calls per 60s, see ingestion/rate_limiter.py)
  and capped at MAX_CAPTIONS_PER_PDF images per document as a hard safety
  valve, so a single icon-heavy PDF can never make a build run unbounded.
"""

import gc
import logging
import sys
from pathlib import Path

# Make sure src/ is importable when running from the project root.
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from src.config import (
    DATA_RAW_DIR,
    DATA_PROCESSED_DIR,
    IMAGE_DIR,
    CAPTION_RPM_LIMIT,
    MAX_CAPTIONS_PER_PDF,
)
from src.ingestion.extract import extract_pdf
from src.ingestion.chunk import chunk_page
from src.ingestion.rate_limiter import SlidingWindowRateLimiter
from src.embeddings.caption import caption_image
from src.retrieval.vector_store import add_chunks
from src.retrieval.sparse import build_bm25_index

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger("build_index")

# Shared across all PDFs in this run -- the rate limit is global to the
# Groq account, not per-document.
_caption_limiter = SlidingWindowRateLimiter(limit=CAPTION_RPM_LIMIT, window_seconds=60.0)


def process_pdf(pdf_path: Path) -> list[dict]:
    """
    Extract, chunk, and caption one PDF. Returns list of chunk dicts ready
    for embedding and indexing.
    """
    logger.info(f"Processing: {pdf_path.name}")
    pages = extract_pdf(pdf_path, image_output_dir=IMAGE_DIR)

    all_chunks = []
    captions_used = 0
    captions_skipped_cap = 0

    for page in pages:
        # Text chunks. chunk_page reads source_doc/page_number from the
        # ExtractedPage object itself -- no extra kwarg needed.
        text_chunks = chunk_page(page)
        all_chunks.extend([c.to_dict() for c in text_chunks])

        # Image captions — each image becomes a chunk of type "image_caption"
        for img_path_str in page.image_paths:
            if captions_used >= MAX_CAPTIONS_PER_PDF:
                captions_skipped_cap += 1
                continue

            img_path = Path(img_path_str)
            try:
                # Blocks only as long as needed to stay within the RPM
                # window -- guarantees no 429s rather than approximating.
                _caption_limiter.wait_if_needed()
                caption = caption_image(img_path_str)
                caption_chunk = {
                    "chunk_id": f"{page.source_doc}_p{page.page_number}_img_{img_path.stem}",
                    "text": caption,
                    "source_doc": page.source_doc,
                    "page_number": page.page_number,
                    "chunk_type": "image_caption",
                }
                all_chunks.append(caption_chunk)
                captions_used += 1
            except Exception as e:
                logger.warning(f"Caption failed for {img_path}: {e}")

    if captions_skipped_cap:
        logger.warning(
            f"  Hit MAX_CAPTIONS_PER_PDF cap ({MAX_CAPTIONS_PER_PDF}) for "
            f"{pdf_path.name} — {captions_skipped_cap} additional image(s) "
            f"skipped. Text content is unaffected. Raise MAX_CAPTIONS_PER_PDF "
            f"in .env if you need every diagram captioned."
        )

    logger.info(f"  → {len(all_chunks)} chunks from {pdf_path.name} ({captions_used} captioned)")
    return all_chunks


def main():
    pdf_files = sorted(DATA_RAW_DIR.glob("*.pdf"))

    if not pdf_files:
        logger.error(
            f"No PDF files found in {DATA_RAW_DIR}. "
            "Add AWS documentation PDFs and re-run."
        )
        sys.exit(1)

    logger.info(f"Found {len(pdf_files)} PDF(s): {[p.name for p in pdf_files]}")

    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    all_chunks_for_bm25 = []

    for pdf_path in pdf_files:
        # Process one PDF at a time to keep memory low.
        chunks = process_pdf(pdf_path)

        # Store in Chroma. add_chunks() embeds the texts internally, so we
        # don't need to call embed_texts() ourselves here.
        logger.info(f"  Embedding + adding {len(chunks)} chunks to Chroma ...")
        add_chunks(chunks)

        all_chunks_for_bm25.extend(chunks)

        # Free memory before next PDF.
        del chunks
        gc.collect()
        logger.info(f"  Done. Memory freed.")

    # Build BM25 index over the entire corpus.
    logger.info(f"Building BM25 index over {len(all_chunks_for_bm25)} total chunks ...")
    build_bm25_index(all_chunks_for_bm25)

    logger.info("\n✅ Index build complete.")
    logger.info(f"   Chroma DB: {DATA_PROCESSED_DIR / 'chroma_db'}")
    logger.info(f"   BM25 index: {DATA_PROCESSED_DIR / 'bm25_index.pkl'}")
    logger.info("\nNext steps:")
    logger.info("  1. git add data/processed/ && git commit -m 'add pre-built index'")
    logger.info("  2. uvicorn src.api.main:app --reload --port 8000")
    logger.info("  3. streamlit run app.py")


if __name__ == "__main__":
    main()