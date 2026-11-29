"""Central configuration. Every other module reads settings from here
instead of calling os.environ directly, so there is exactly one place
to change a model name, a path, or a default."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = BASE_DIR / "data" / "raw"
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
IMAGE_DIR = DATA_PROCESSED_DIR / "images"
CHROMA_DIR = DATA_PROCESSED_DIR / "chroma_db"
BM25_INDEX_PATH = DATA_PROCESSED_DIR / "bm25_index.pkl"

# --- API keys ---
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

# --- Model names ---
# Groq renames/retires models periodically. If a call fails with a
# "model not found" error, check the current list at
# https://console.groq.com/docs/models and update these two lines.
GENERATION_MODEL = os.environ.get("GENERATION_MODEL", "openai/gpt-oss-20b")
VISION_MODEL = os.environ.get("VISION_MODEL", "qwen/qwen3.8-27b")

# Small, CPU-friendly models chosen specifically for low-RAM machines.
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
RERANK_MODEL = os.environ.get("RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")

# --- Image filtering ---
# AWS documentation PDFs embed service icons at HIGH pixel resolution (often
# 150-300px) for crisp rendering, even though they display tiny (20-40pt) on
# the actual page. Filtering by raw pixel size doesn't catch these. Instead
# we filter by the image's ACTUAL ON-PAGE DISPLAY SIZE in PDF points (1/72
# inch), via page.get_image_rects(xref) -- this reliably distinguishes real
# diagrams/screenshots (typically 150pt+ on the page) from icons (usually
# under 60pt) regardless of the source file's pixel resolution.
MIN_IMAGE_DISPLAY_POINTS = float(os.environ.get("MIN_IMAGE_DISPLAY_POINTS", 100))

# --- Groq rate-limit safety ---
# Free tier is 30 requests/minute for Llama 4 Scout. A fixed sleep() is only
# an approximation and can still drift into 429s under real network jitter.
# Instead we use a sliding-window limiter (see ingestion/rate_limiter.py)
# that tracks the timestamp of every call and guarantees we never exceed
# CAPTION_RPM_LIMIT calls in any rolling 60-second window.
CAPTION_RPM_LIMIT = int(os.environ.get("CAPTION_RPM_LIMIT", 25))  # under the 30 cap, with margin

# Hard safety cap: maximum images captioned per single PDF. Bounds worst-case
# runtime so a single icon-heavy document can never make a build run for an
# unbounded amount of time. Remaining images are simply skipped (logged),
# not an error -- text content is unaffected either way.
MAX_CAPTIONS_PER_PDF = int(os.environ.get("MAX_CAPTIONS_PER_PDF", 30))

# --- Retrieval tuning ---
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", 500))       # words per text chunk
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", 100))  # word overlap between chunks
TOP_K_DENSE = int(os.environ.get("TOP_K_DENSE", 10))
TOP_K_SPARSE = int(os.environ.get("TOP_K_SPARSE", 10))
TOP_K_FINAL = int(os.environ.get("TOP_K_FINAL", 5))
EMBED_BATCH_SIZE = int(os.environ.get("EMBED_BATCH_SIZE", 8))  # kept small for 4GB RAM

for _d in (DATA_RAW_DIR, DATA_PROCESSED_DIR, IMAGE_DIR):
    _d.mkdir(parents=True, exist_ok=True)