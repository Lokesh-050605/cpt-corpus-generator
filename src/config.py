# config.py
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Project paths ─────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR     = PROJECT_ROOT / "data"
INPUT_DIR    = DATA_DIR / "input"
OUTPUT_DIR   = DATA_DIR / "output"
CACHE_DIR    = DATA_DIR / "cache"
LOGS_DIR     = PROJECT_ROOT / "logs"

for _dir in [DATA_DIR, INPUT_DIR, OUTPUT_DIR, CACHE_DIR, LOGS_DIR]:
    _dir.mkdir(parents=True, exist_ok=True)

# ── API keys ──────────────────────────────────────────────────────────────────
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY not found in .env file")

# ── LLM ───────────────────────────────────────────────────────────────────────
GEMINI_MODEL  = os.getenv("GEMINI_MODEL", "gemma-3-27b-it")
TEMPERATURE   = float(os.getenv("TEMPERATURE", 0.3))
MAX_TOKENS    = int(os.getenv("MAX_TOKENS", 2048))

# ── Document parsing ──────────────────────────────────────────────────────────
SUPPORTED_FORMATS = [".pdf", ".docx", ".txt", ".md", ".html"]
OCR_DPI           = int(os.getenv("OCR_DPI", 200))   # DPI for rasterising scanned PDFs

# ── Web search ────────────────────────────────────────────────────────────────
MAX_WEB_RESULTS    = int(os.getenv("MAX_WEB_RESULTS", 5))
MAX_TERMS_TO_SEARCH = int(os.getenv("MAX_TERMS_TO_SEARCH", 50))
USER_AGENT         = os.getenv(
    "USER_AGENT",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
)
REQUEST_TIMEOUT    = int(os.getenv("REQUEST_TIMEOUT", 10))

# ── Quality control ───────────────────────────────────────────────────────────
MIN_TEXT_LENGTH   = int(os.getenv("MIN_TEXT_LENGTH", 100))
MAX_TEXT_LENGTH   = int(os.getenv("MAX_TEXT_LENGTH", 10000))
DEDUP_THRESHOLD   = float(os.getenv("DEDUP_THRESHOLD", 0.85))
QUALITY_THRESHOLD = float(os.getenv("QUALITY_THRESHOLD", 0.6))

# ── Chunk / corpus ────────────────────────────────────────────────────────────
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 1000))
