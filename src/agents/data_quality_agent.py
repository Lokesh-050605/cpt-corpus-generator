# data_quality_agent.py
"""
Stage 4 — Data Quality Agent
Cleans, deduplicates, and scores the assembled raw corpus.
"""

import re
from typing import List, Dict, Set

from src.config import MIN_TEXT_LENGTH, MAX_TEXT_LENGTH, DEDUP_THRESHOLD, QUALITY_THRESHOLD
from src.utils import setup_logger, compute_text_hash, calculate_similarity

logger = setup_logger(__name__)


class DataQualityAgent:
    """
    Applies a four-stage quality pipeline to the raw corpus:
      1. Noise removal  (regex-based boilerplate strips)
      2. Length filter  (min / max characters)
      3. Deduplication  (exact hash → near-duplicate Jaccard)
      4. Quality score  (heuristic scoring → threshold filter)
    """

    def __init__(
        self,
        min_length: int = MIN_TEXT_LENGTH,
        max_length: int = MAX_TEXT_LENGTH,
        dedup_threshold: float = DEDUP_THRESHOLD,
        quality_threshold: float = QUALITY_THRESHOLD,
    ):
        self.min_length        = min_length
        self.max_length        = max_length
        self.dedup_threshold   = dedup_threshold
        self.quality_threshold = quality_threshold
        logger.info("DataQualityAgent initialised")

    # ── Noise removal ─────────────────────────────────────────────────────────

    _NOISE_PATTERNS = [
        r'©\s*\d{4}.*?rights\s+reserved',
        r'privacy\s+policy',
        r'terms\s+of\s+(service|use)',
        r'cookie\s+policy',
        r'skip\s+to\s+(main\s+)?content',
        r'sign\s+up\s*\|?\s*log\s*in',
        r'share\s+on\s+(facebook|twitter|linkedin)',
        r'subscribe\s+to\s+our\s+newsletter',
        r'all\s+rights\s+reserved',
    ]
    _COMPILED_NOISE = [
        re.compile(p, re.IGNORECASE | re.DOTALL) for p in _NOISE_PATTERNS
    ]

    def remove_noise(self, text: str) -> str:
        for pattern in self._COMPILED_NOISE:
            text = pattern.sub("", text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    # ── Length filter ─────────────────────────────────────────────────────────

    def filter_by_length(self, texts: List[str]) -> List[str]:
        filtered = [t for t in texts if self.min_length <= len(t) <= self.max_length]
        logger.info(f"Length filter: {len(filtered)}/{len(texts)} kept")
        return filtered

    # ── Exact deduplication ───────────────────────────────────────────────────

    def remove_exact_duplicates(self, texts: List[str]) -> List[str]:
        seen: Set[str] = set()
        unique = []
        for text in texts:
            h = compute_text_hash(text)
            if h not in seen:
                seen.add(h)
                unique.append(text)
        removed = len(texts) - len(unique)
        logger.info(f"Exact dedup: removed {removed} duplicates")
        return unique

    # ── Near-duplicate removal ────────────────────────────────────────────────

    def remove_near_duplicates(self, texts: List[str]) -> List[str]:
        if len(texts) <= 1:
            return texts

        sorted_texts = sorted(texts, key=len, reverse=True)
        unique: List[str] = []

        for i, text in enumerate(sorted_texts):
            is_dup = any(
                calculate_similarity(text, u) >= self.dedup_threshold
                for u in unique
            )
            if not is_dup:
                unique.append(text)
            if i % 200 == 0 and i > 0:
                logger.info(f"  Near-dedup progress: {i}/{len(sorted_texts)}")

        removed = len(texts) - len(unique)
        logger.info(f"Near-dedup: removed {removed} near-duplicates")
        return unique

    # ── Quality scoring ───────────────────────────────────────────────────────

    def calculate_quality_score(self, text: str) -> float:
        score = 0.0
        words = text.split()
        wc    = len(words)

        # Length bonus
        if 50 <= wc <= 500:
            score += 0.3
        elif wc > 30:
            score += 0.2

        # Sentence count
        sentences = re.split(r'[.!?]+', text)
        if len(sentences) >= 3:
            score += 0.2

        # Capitalisation
        cap = sum(1 for s in sentences if s.strip() and s.strip()[0].isupper())
        if cap / max(len(sentences), 1) > 0.7:
            score += 0.2

        # Alnum ratio
        alnum = sum(c.isalnum() for c in text)
        if alnum / max(len(text), 1) > 0.7:
            score += 0.1

        # Vocabulary diversity
        unique_words = len({w.lower() for w in words})
        if wc > 0 and unique_words / wc > 0.5:
            score += 0.2

        return min(score, 1.0)

    def filter_by_quality(self, texts: List[str]) -> List[str]:
        scored = [
            (t, self.calculate_quality_score(t))
            for t in texts
            if self.calculate_quality_score(t) >= self.quality_threshold
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        filtered = [t for t, _ in scored]
        logger.info(f"Quality filter: {len(filtered)}/{len(texts)} kept")
        return filtered

    # ── Full pipeline ─────────────────────────────────────────────────────────

    def clean_corpus(self, texts: List[str]) -> List[str]:
        logger.info(f"Starting quality pipeline on {len(texts)} texts…")

        texts = [self.remove_noise(t) for t in texts]
        texts = self.filter_by_length(texts)
        texts = self.remove_exact_duplicates(texts)
        texts = self.remove_near_duplicates(texts)
        texts = self.filter_by_quality(texts)

        logger.info(f"Quality pipeline done: {len(texts)} texts retained")
        return texts

    # ── Analysis ──────────────────────────────────────────────────────────────

    def analyze_corpus_quality(self, texts: List[str]) -> Dict:
        if not texts:
            return {"total_texts": 0, "total_words": 0}

        scores = [self.calculate_quality_score(t) for t in texts]
        total_words = sum(len(t.split()) for t in texts)

        analysis = {
            "total_texts":         len(texts),
            "total_words":         total_words,
            "avg_text_length_words": round(total_words / len(texts), 1),
            "avg_quality_score":   round(sum(scores) / len(scores), 3),
            "min_quality":         round(min(scores), 3),
            "max_quality":         round(max(scores), 3),
            "high_quality_count":  sum(1 for s in scores if s >= 0.8),
            "medium_quality_count":sum(1 for s in scores if 0.6 <= s < 0.8),
            "low_quality_count":   sum(1 for s in scores if s < 0.6),
        }

        logger.info(
            f"Corpus quality | avg={analysis['avg_quality_score']} "
            f"words={analysis['total_words']} "
            f"hi={analysis['high_quality_count']} "
            f"med={analysis['medium_quality_count']}"
        )
        return analysis
