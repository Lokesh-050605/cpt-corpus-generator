from typing import List, Dict, Set, Tuple
from collections import defaultdict
import re

from src.config import MIN_TEXT_LENGTH, MAX_TEXT_LENGTH, DEDUP_THRESHOLD, QUALITY_THRESHOLD
from src.utils import setup_logger, compute_text_hash, calculate_similarity

logger = setup_logger(__name__)

class DataQualityAgent:
    """Agent for ensuring data quality and deduplication"""
    
    def __init__(self, 
                 min_length: int = MIN_TEXT_LENGTH,
                 max_length: int = MAX_TEXT_LENGTH,
                 dedup_threshold: float = DEDUP_THRESHOLD,
                 quality_threshold: float = QUALITY_THRESHOLD):
        self.min_length = min_length
        self.max_length = max_length
        self.dedup_threshold = dedup_threshold
        self.quality_threshold = quality_threshold
        logger.info("DataQualityAgent initialized")
    
    def filter_by_length(self, texts: List[str]) -> List[str]:
        """Filter texts by length constraints"""
        logger.info(f"Filtering {len(texts)} texts by length...")
        
        filtered = [
            text for text in texts 
            if self.min_length <= len(text) <= self.max_length
        ]
        
        logger.info(f"Kept {len(filtered)}/{len(texts)} texts after length filter")
        return filtered
    
    def remove_exact_duplicates(self, texts: List[str]) -> List[str]:
        """Remove exact duplicate texts using hashing"""
        logger.info(f"Removing exact duplicates from {len(texts)} texts...")
        
        seen_hashes = set()
        unique_texts = []
        
        for text in texts:
            text_hash = compute_text_hash(text)
            
            if text_hash not in seen_hashes:
                seen_hashes.add(text_hash)
                unique_texts.append(text)
        
        duplicates_removed = len(texts) - len(unique_texts)
        logger.info(f"Removed {duplicates_removed} exact duplicates")
        
        return unique_texts
    
    def remove_near_duplicates(self, texts: List[str]) -> List[str]:
        """Remove near-duplicate texts using similarity comparison"""
        logger.info(f"Removing near duplicates from {len(texts)} texts...")
        
        if len(texts) <= 1:
            return texts
        
        # Sort by length (keep longer versions)
        sorted_texts = sorted(texts, key=len, reverse=True)
        
        unique_texts = []
        
        for i, text in enumerate(sorted_texts):
            is_duplicate = False
            
            # Compare with already selected unique texts
            for unique_text in unique_texts:
                similarity = calculate_similarity(text, unique_text)
                
                if similarity >= self.dedup_threshold:
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                unique_texts.append(text)
            
            # Progress for large datasets
            if i % 100 == 0 and i > 0:
                logger.info(f"Processed {i}/{len(sorted_texts)} texts")
        
        duplicates_removed = len(texts) - len(unique_texts)
        logger.info(f"Removed {duplicates_removed} near duplicates")
        
        return unique_texts
    
    def calculate_quality_score(self, text: str) -> float:
        """Calculate quality score for a text"""
        score = 0.0
        
        # Length score (prefer moderate length)
        words = text.split()
        word_count = len(words)
        if 50 <= word_count <= 500:
            score += 0.3
        elif word_count > 30:
            score += 0.2
        
        # Sentence structure score
        sentences = re.split(r'[.!?]+', text)
        if len(sentences) >= 3:
            score += 0.2
        
        # Capitalization score (proper sentences)
        capitalized_sentences = sum(1 for s in sentences if s.strip() and s.strip()[0].isupper())
        if capitalized_sentences / max(len(sentences), 1) > 0.7:
            score += 0.2
        
        # Alphanumeric ratio (avoid gibberish)
        alnum_chars = sum(c.isalnum() for c in text)
        if alnum_chars / len(text) > 0.7:
            score += 0.1
        
        # Vocabulary diversity
        unique_words = len(set(word.lower() for word in words))
        if word_count > 0 and unique_words / word_count > 0.5:
            score += 0.2
        
        return min(score, 1.0)
    
    def filter_by_quality(self, texts: List[str]) -> List[str]:
        """Filter texts by quality score"""
        logger.info(f"Filtering {len(texts)} texts by quality...")
        
        scored_texts = []
        for text in texts:
            score = self.calculate_quality_score(text)
            if score >= self.quality_threshold:
                scored_texts.append((text, score))
        
        # Sort by quality score (descending)
        scored_texts.sort(key=lambda x: x[1], reverse=True)
        
        filtered_texts = [text for text, score in scored_texts]
        
        logger.info(f"Kept {len(filtered_texts)}/{len(texts)} texts after quality filter")
        return filtered_texts
    
    def remove_noisy_content(self, text: str) -> str:
        """Remove common noisy patterns from text"""
        # Remove navigation elements
        noise_patterns = [
            r'©\s*\d{4}.*?rights reserved',
            r'privacy policy',
            r'terms of service',
            r'cookie policy',
            r'skip to (main )?content',
            r'sign up|log in|login|logout',
            r'share on (facebook|twitter|linkedin)',
            r'subscribe to our newsletter',
            r'all rights reserved',
        ]
        
        cleaned = text
        for pattern in noise_patterns:
            cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE)
        
        # Remove excessive line breaks
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        
        return cleaned.strip()
    
    def clean_corpus(self, texts: List[str]) -> List[str]:
        """Apply all cleaning steps"""
        logger.info("Cleaning corpus...")
        
        # Remove noise from each text
        cleaned_texts = [self.remove_noisy_content(text) for text in texts]
        
        # Filter by length
        cleaned_texts = self.filter_by_length(cleaned_texts)
        
        # Remove duplicates
        cleaned_texts = self.remove_exact_duplicates(cleaned_texts)
        cleaned_texts = self.remove_near_duplicates(cleaned_texts)
        
        # Filter by quality
        cleaned_texts = self.filter_by_quality(cleaned_texts)
        
        logger.info(f"Cleaning complete. Final corpus: {len(cleaned_texts)} texts")
        return cleaned_texts
    
    def analyze_corpus_quality(self, texts: List[str]) -> Dict:
        """Analyze quality metrics of the corpus"""
        logger.info("Analyzing corpus quality...")
        
        total_words = sum(len(text.split()) for text in texts)
        quality_scores = [self.calculate_quality_score(text) for text in texts]
        
        analysis = {
            'total_texts': len(texts),
            'total_words': total_words,
            'avg_text_length': total_words / len(texts) if texts else 0,
            'avg_quality_score': sum(quality_scores) / len(quality_scores) if quality_scores else 0,
            'min_quality': min(quality_scores) if quality_scores else 0,
            'max_quality': max(quality_scores) if quality_scores else 0,
            'high_quality_count': sum(1 for s in quality_scores if s >= 0.8),
            'medium_quality_count': sum(1 for s in quality_scores if 0.6 <= s < 0.8),
            'low_quality_count': sum(1 for s in quality_scores if s < 0.6),
        }
        
        logger.info(f"Quality Analysis:")
        logger.info(f"  Total texts: {analysis['total_texts']}")
        logger.info(f"  Total words: {analysis['total_words']}")
        logger.info(f"  Avg quality: {analysis['avg_quality_score']:.2f}")
        logger.info(f"  High quality: {analysis['high_quality_count']}")
        
        return analysis
    
    def extract_unique_vocabulary(self, texts: List[str]) -> Set[str]:
        """Extract unique vocabulary from corpus"""
        vocabulary = set()
        
        for text in texts:
            words = text.lower().split()
            vocabulary.update(words)
        
        logger.info(f"Extracted {len(vocabulary)} unique terms")
        return vocabulary

# Test function
if __name__ == "__main__":
    agent = DataQualityAgent()
    
    # Test data
    test_texts = [
        "This is a good quality text with proper sentences. It has multiple sentences. Quality matters.",
        "This is a good quality text with proper sentences. It has multiple sentences. Quality matters.",  # Duplicate
        "short",  # Too short
        "x" * 15000,  # Too long
        "Another high quality text about machine learning and AI. It contains useful information.",
    ]
    
    cleaned = agent.clean_corpus(test_texts)
    print(f"\nCleaned corpus: {len(cleaned)} texts")
    
    analysis = agent.analyze_corpus_quality(cleaned)
    print(f"Average quality: {analysis['avg_quality_score']:.2f}")
