import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
load_dotenv()

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
INPUT_DIR = DATA_DIR / "input"
OUTPUT_DIR = DATA_DIR / "output"
CACHE_DIR = DATA_DIR / "cache"
LOGS_DIR = PROJECT_ROOT / "logs"

# Create directories if they don't exist
for dir_path in [DATA_DIR, INPUT_DIR, OUTPUT_DIR, CACHE_DIR, LOGS_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

# API Configuration
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY not found in .env file")

# Agent Configuration
MAX_WEB_RESULTS = int(os.getenv("MAX_WEB_RESULTS", 5))
MAX_TERMS_TO_SEARCH = int(os.getenv("MAX_TERMS_TO_SEARCH", 50))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 1000))
QUALITY_THRESHOLD = float(os.getenv("QUALITY_THRESHOLD", 0.6))

# LLM Configuration
GEMINI_MODEL = "gemma-3-27b-it"
TEMPERATURE = 0.3
MAX_TOKENS = 2048

# Document Processing
SUPPORTED_FORMATS = ['.pdf', '.docx', '.txt', '.md', '.html']

# Web Search
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
REQUEST_TIMEOUT = 10

# Quality Control
MIN_TEXT_LENGTH = 100
MAX_TEXT_LENGTH = 10000
DEDUP_THRESHOLD = 0.85
