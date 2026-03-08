# web_search_agent.py
"""
Stage 3-B — Web Search Agent
Executes the web_search_queries from the corpus-building plan.
Fetches, extracts, and returns clean text from real web pages.
"""

import time
import re
from typing import List, Dict, Optional
from urllib.parse import urlparse

import requests
import trafilatura
from duckduckgo_search import DDGS

from src.config import MAX_WEB_RESULTS, USER_AGENT, REQUEST_TIMEOUT
from src.utils import setup_logger, clean_text

logger = setup_logger(__name__)

# Domains that rarely contain useful educational content
_BLOCKED_DOMAINS = {
    "pinterest.com", "instagram.com", "facebook.com", "twitter.com",
    "tiktok.com", "reddit.com", "quora.com", "amazon.com",
    "ebay.com", "youtube.com", "linkedin.com",
}


class WebSearchAgent:
    """
    Searches the web for each query in the plan and extracts article text.

    Public methods
    --------------
    search_and_extract(queries, extract_top_n, delay) → List[str]
        For each query: search → pick top-N URLs → extract text → return chunks.

    extract_from_urls(urls, delay) → List[str]
        Extract text from a pre-supplied list of URLs (e.g. from documents).
    """

    def __init__(
        self,
        max_results: int = MAX_WEB_RESULTS,
        min_word_count: int = 80,
    ):
        self.max_results    = max_results
        self.min_word_count = min_word_count
        self.session        = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        logger.info(f"WebSearchAgent ready (max_results={max_results})")

    # ── URL helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _is_valid_url(url: str) -> bool:
        try:
            p = urlparse(url)
            if p.scheme not in ("http", "https"):
                return False
            host = p.netloc.lower().lstrip("www.")
            if any(host.endswith(d) for d in _BLOCKED_DOMAINS):
                return False
            return bool(p.netloc)
        except Exception:
            return False

    # ── Search ────────────────────────────────────────────────────────────────

    def search(self, query: str) -> List[str]:
        """Return a list of URLs for the given search query."""
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(
                    query,
                    max_results=self.max_results,
                    region="wt-wt",
                    safesearch="moderate",
                ))
            urls = [r.get("href", "") for r in results]
            urls = [u for u in urls if self._is_valid_url(u)]
            logger.info(f"Search '{query[:60]}' → {len(urls)} URLs")
            return urls
        except Exception as e:
            logger.error(f"Search failed for '{query}': {e}")
            return []

    # ── Content extraction ────────────────────────────────────────────────────

    def extract_url(self, url: str) -> Optional[str]:
        """
        Download and extract main article text from a URL.
        Returns clean text or None if extraction fails / content too short.
        """
        try:
            downloaded = trafilatura.fetch_url(url)
            if not downloaded:
                return None

            text = trafilatura.extract(
                downloaded,
                include_comments=False,
                include_tables=True,
                no_fallback=False,
                favor_precision=True,
            )
            if not text:
                return None

            word_count = len(text.split())
            if word_count < self.min_word_count:
                logger.debug(f"Skipped {url} — only {word_count} words")
                return None

            # Light cleanup
            text = re.sub(r'\n{3,}', '\n\n', text).strip()
            logger.info(f"Extracted {word_count} words from {urlparse(url).netloc}")
            return text

        except Exception as e:
            logger.debug(f"Extraction error for {url}: {e}")
            return None

    # ── Pipeline ──────────────────────────────────────────────────────────────

    def search_and_extract(
        self,
        queries: List[str],
        extract_top_n: int = 3,
        search_delay: float = 2.5,
        extract_delay: float = 1.0,
    ) -> List[str]:
        """
        For each query: search → deduplicate URLs → extract text.
        Returns a flat list of extracted text chunks.
        """
        logger.info(f"Processing {len(queries)} search queries…")

        all_urls: dict[str, bool] = {}   # url → already_visited

        # Phase 1: collect URLs
        for i, query in enumerate(queries):
            urls = self.search(query)
            for url in urls[:extract_top_n]:
                all_urls.setdefault(url, False)
            if i < len(queries) - 1:
                time.sleep(search_delay)

        unique_urls = [u for u, _ in all_urls.items()]
        logger.info(f"Collected {len(unique_urls)} unique URLs from {len(queries)} queries")

        # Phase 2: extract content
        chunks: List[str] = []
        for i, url in enumerate(unique_urls):
            text = self.extract_url(url)
            if text:
                chunks.append(text)
            if i < len(unique_urls) - 1:
                time.sleep(extract_delay)

        logger.info(f"Web search complete | {len(chunks)}/{len(unique_urls)} URLs extracted")
        return chunks

    def extract_from_urls(
        self,
        urls: List[str],
        delay: float = 1.0,
    ) -> List[str]:
        """
        Extract content from a pre-supplied list of URLs.
        Typically the URLs embedded in the source documents.
        """
        valid  = [u for u in urls if self._is_valid_url(u)]
        logger.info(f"Extracting from {len(valid)} document URLs…")

        chunks: List[str] = []
        for i, url in enumerate(valid[:50]):   # cap at 50
            text = self.extract_url(url)
            if text:
                chunks.append(text)
            if i < len(valid) - 1:
                time.sleep(delay)

        logger.info(f"Extracted {len(chunks)} chunks from document URLs")
        return chunks

    # ── Convenience wrapper for the orchestrator ──────────────────────────────

    def run_from_plan(
        self,
        plan: Dict,
        knowledge: Dict,
        extract_top_n: int = 3,
    ) -> List[str]:
        """
        Full web-research pipeline driven by the corpus plan.
        Also extracts content from URLs found in the source documents.
        """
        queries   = plan.get("web_search_queries", [])
        doc_urls  = knowledge.get("urls", [])

        chunks: List[str] = []

        if queries:
            chunks.extend(self.search_and_extract(queries, extract_top_n=extract_top_n))

        if doc_urls:
            chunks.extend(self.extract_from_urls(doc_urls))

        logger.info(f"Total web chunks collected: {len(chunks)}")
        return chunks
