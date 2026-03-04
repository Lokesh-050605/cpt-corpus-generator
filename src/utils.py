import re
import hashlib
import logging
from typing import List, Dict, Set
from datetime import datetime
from pathlib import Path
from colorama import Fore, Style, init

# Initialize colorama
init(autoreset=True)

# Setup logging
def setup_logger(name: str, log_file: str = None) -> logging.Logger:
    """Setup logger with file and console handlers"""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_format = logging.Formatter(
        f'{Fore.CYAN}%(asctime)s{Style.RESET_ALL} - '
        f'{Fore.GREEN}%(name)s{Style.RESET_ALL} - '
        f'%(levelname)s - %(message)s',
        datefmt='%H:%M:%S'
    )
    console_handler.setFormatter(console_format)
    logger.addHandler(console_handler)
    
    # File handler
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        file_format = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(file_format)
        logger.addHandler(file_handler)
    
    return logger

# Text cleaning utilities
def clean_text(text: str) -> str:
    """Clean and normalize text"""
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text)
    # Remove special characters but keep basic punctuation
    text = re.sub(r'[^\w\s.,;:!?()\-\']', '', text)
    # Remove multiple punctuation
    text = re.sub(r'([.,;:!?]){2,}', r'\1', text)
    return text.strip()

def extract_abbreviations(text: str) -> Dict[str, str]:
    """Extract abbreviations and their expansions from text"""
    # Pattern: ABC (Abstract Base Class) or Abstract Base Class (ABC)
    pattern1 = r'([A-Z]{2,})\s*\(([^)]+)\)'
    pattern2 = r'([^(]+)\s*\(([A-Z]{2,})\)'
    
    abbreviations = {}
    
    for match in re.finditer(pattern1, text):
        abbr, expansion = match.groups()
        if len(abbr) <= 10 and len(expansion.split()) <= 8:
            abbreviations[abbr] = expansion.strip()
    
    for match in re.finditer(pattern2, text):
        expansion, abbr = match.groups()
        if len(abbr) <= 10 and len(expansion.split()) <= 8:
            abbreviations[abbr] = expansion.strip()
    
    return abbreviations

def extract_urls(text: str) -> List[str]:
    """Extract URLs from text"""
    url_pattern = r'https?://(?:www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b(?:[-a-zA-Z0-9()@:%_\+.~#?&/=]*)'
    urls = re.findall(url_pattern, text)
    return list(set(urls))

def extract_technical_terms(text: str, min_freq: int = 2) -> List[str]:
    """Extract potentially technical terms based on patterns"""
    # Look for capitalized terms, hyphenated terms, and camelCase
    patterns = [
        r'\b[A-Z][a-z]+(?:[A-Z][a-z]+)+\b',  # CamelCase
        r'\b[a-z]+(?:-[a-z]+)+\b',  # hyphenated-terms
        r'\b[A-Z]{2,}\b',  # ACRONYMS
    ]
    
    terms = []
    for pattern in patterns:
        terms.extend(re.findall(pattern, text))
    
    # Frequency filter
    from collections import Counter
    term_freq = Counter(terms)
    filtered_terms = [term for term, freq in term_freq.items() if freq >= min_freq]
    
    return filtered_terms

def compute_text_hash(text: str) -> str:
    """Compute SHA256 hash of text for deduplication"""
    return hashlib.sha256(text.encode()).hexdigest()

def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 100) -> List[str]:
    """Split text into overlapping chunks"""
    words = text.split()
    chunks = []
    
    for i in range(0, len(words), chunk_size - overlap):
        chunk = ' '.join(words[i:i + chunk_size])
        if len(chunk.split()) > 50:  # Minimum chunk size
            chunks.append(chunk)
    
    return chunks

def calculate_similarity(text1: str, text2: str) -> float:
    """Calculate Jaccard similarity between two texts"""
    words1 = set(text1.lower().split())
    words2 = set(text2.lower().split())
    
    if not words1 or not words2:
        return 0.0
    
    intersection = len(words1.intersection(words2))
    union = len(words1.union(words2))
    
    return intersection / union if union > 0 else 0.0

def format_metadata(metadata: Dict) -> str:
    """Format metadata dictionary for display"""
    lines = []
    for key, value in metadata.items():
        if isinstance(value, list):
            lines.append(f"{key}: {len(value)} items")
        elif isinstance(value, dict):
            lines.append(f"{key}: {len(value)} entries")
        else:
            lines.append(f"{key}: {value}")
    return "\n".join(lines)

def save_json(data: Dict, filepath: Path):
    """Save data as JSON file"""
    import json
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def load_json(filepath: Path) -> Dict:
    """Load JSON file"""
    import json
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def print_banner(text: str):
    """Print a colored banner"""
    width = len(text) + 4
    print(f"\n{Fore.YELLOW}{'=' * width}")
    print(f"{Fore.YELLOW}  {text}")
    print(f"{Fore.YELLOW}{'=' * width}{Style.RESET_ALL}\n")

def print_progress(current: int, total: int, prefix: str = "Progress"):
    """Print progress bar"""
    percentage = (current / total) * 100
    bar_length = 40
    filled = int(bar_length * current / total)
    bar = '█' * filled + '░' * (bar_length - filled)
    print(f"\r{prefix}: |{bar}| {percentage:.1f}% ({current}/{total})", end='', flush=True)
    if current == total:
        print()
