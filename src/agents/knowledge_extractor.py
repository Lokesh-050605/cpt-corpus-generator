import re
from typing import List, Dict, Set
from collections import Counter
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize

from src.utils import setup_logger, extract_abbreviations, extract_technical_terms

logger = setup_logger(__name__)

# Download required NLTK data
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt', quiet=True)

try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords', quiet=True)

class KnowledgeExtractor:
    """Agent for extracting domain knowledge from documents"""
    
    def __init__(self, min_term_freq: int = 2, max_terms: int = 100):
        self.min_term_freq = min_term_freq
        self.max_terms = max_terms
        self.stop_words = set(stopwords.words('english'))
        logger.info("KnowledgeExtractor initialized")
    
    def extract_abbreviations_from_docs(self, documents: List[Dict]) -> Dict[str, str]:
        """Extract all abbreviations from documents"""
        logger.info("Extracting abbreviations from documents...")
        
        all_abbreviations = {}
        
        for doc in documents:
            text = doc.get('raw_text', doc.get('text', ''))
            abbrevs = extract_abbreviations(text)
            all_abbreviations.update(abbrevs)
        
        logger.info(f"Found {len(all_abbreviations)} unique abbreviations")
        return all_abbreviations
    
    def extract_key_terms(self, documents: List[Dict]) -> List[str]:
        """Extract key technical terms from documents"""
        logger.info("Extracting key terms from documents...")
        
        all_terms = []
        
        for doc in documents:
            text = doc.get('text', '')
            
            # Extract technical patterns
            technical_terms = extract_technical_terms(text, self.min_term_freq)
            all_terms.extend(technical_terms)
            
            # Extract noun phrases (potential domain terms)
            words = word_tokenize(text.lower())
            
            # Filter for meaningful terms
            filtered_words = [
                word for word in words 
                if word.isalnum() 
                and len(word) > 3 
                and word not in self.stop_words
            ]
            
            all_terms.extend(filtered_words)
        
        # Frequency analysis
        term_freq = Counter(all_terms)
        
        # Get top terms by frequency
        top_terms = [
            term for term, freq in term_freq.most_common(self.max_terms * 2)
            if freq >= self.min_term_freq
        ]
        
        # Remove common words and keep domain-specific
        domain_terms = self._filter_domain_terms(top_terms, term_freq)
        
        logger.info(f"Extracted {len(domain_terms)} key terms")
        return domain_terms[:self.max_terms]
    
    def _filter_domain_terms(self, terms: List[str], freq_counter: Counter) -> List[str]:
        """Filter to keep only domain-specific terms"""
        # Common tech/business words to potentially exclude
        common_words = {
            'system', 'process', 'data', 'information', 'management',
            'service', 'business', 'user', 'application', 'software'
        }
        
        filtered = []
        for term in terms:
            # Keep if:
            # 1. Has uppercase letters (likely technical term or acronym)
            # 2. Contains numbers (version numbers, etc.)
            # 3. Has hyphens (compound terms)
            # 4. Not a common word
            
            if (term[0].isupper() or 
                any(c.isdigit() for c in term) or 
                '-' in term or
                term.lower() not in common_words):
                filtered.append(term)
        
        return filtered
    
    def extract_domain_concepts(self, documents: List[Dict]) -> Dict[str, List[str]]:
        """Extract domain concepts organized by category"""
        logger.info("Extracting domain concepts...")
        
        concepts = {
            'abbreviations': [],
            'technical_terms': [],
            'entities': [],
            'processes': [],
            'standards': []
        }
        
        for doc in documents:
            text = doc.get('raw_text', doc.get('text', ''))
            
            # Extract different types of concepts
            
            # Abbreviations
            abbrevs = extract_abbreviations(text)
            concepts['abbreviations'].extend(abbrevs.keys())
            
            # Technical terms (CamelCase, hyphenated)
            tech_pattern = r'\b[A-Z][a-z]+(?:[A-Z][a-z]+)+\b'
            concepts['technical_terms'].extend(re.findall(tech_pattern, text))
            
            # Entities (capitalized phrases)
            entity_pattern = r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b'
            concepts['entities'].extend(re.findall(entity_pattern, text))
            
            # Process terms (words ending in -ing, -tion, -ment)
            process_pattern = r'\b\w+(ing|tion|ment)\b'
            concepts['processes'].extend(re.findall(process_pattern, text.lower()))
            
            # Standards (ISO, RFC, IEEE patterns)
            standard_pattern = r'\b(ISO|RFC|IEEE|ANSI|NIST)\s*\d+\b'
            concepts['standards'].extend(re.findall(standard_pattern, text))
        
        # Deduplicate and count
        for category in concepts:
            unique_items = list(set(concepts[category]))
            concepts[category] = unique_items
        
        logger.info(f"Extracted concepts: {[(k, len(v)) for k, v in concepts.items()]}")
        return concepts
    
    def extract_contextual_snippets(self, documents: List[Dict], terms: List[str], 
                                   context_window: int = 100) -> Dict[str, List[str]]:
        """Extract text snippets around key terms for context"""
        logger.info("Extracting contextual snippets...")
        
        snippets = {term: [] for term in terms}
        
        for doc in documents:
            text = doc.get('text', '')
            
            for term in terms:
                # Find all occurrences
                pattern = re.compile(r'\b' + re.escape(term) + r'\b', re.IGNORECASE)
                
                for match in pattern.finditer(text):
                    start = max(0, match.start() - context_window)
                    end = min(len(text), match.end() + context_window)
                    
                    snippet = text[start:end].strip()
                    if snippet and len(snippet) > 50:
                        snippets[term].append(snippet)
        
        # Keep only unique snippets (limited to 3 per term)
        for term in snippets:
            snippets[term] = list(set(snippets[term]))[:3]
        
        logger.info(f"Extracted contextual snippets for {len(snippets)} terms")
        return snippets
    
    def build_knowledge_base(self, documents: List[Dict]) -> Dict:
        """Build comprehensive knowledge base from documents"""
        logger.info("Building knowledge base...")
        
        knowledge_base = {
            'abbreviations': self.extract_abbreviations_from_docs(documents),
            'key_terms': self.extract_key_terms(documents),
            'domain_concepts': self.extract_domain_concepts(documents),
            'urls': []
        }
        
        # Collect all URLs
        for doc in documents:
            knowledge_base['urls'].extend(doc.get('urls', []))
        
        knowledge_base['urls'] = list(set(knowledge_base['urls']))
        
        # Extract contextual snippets for top terms
        top_terms = knowledge_base['key_terms'][:30]  # Top 30 terms
        knowledge_base['contextual_snippets'] = self.extract_contextual_snippets(
            documents, top_terms
        )
        
        logger.info("Knowledge base built successfully")
        logger.info(f"  - Abbreviations: {len(knowledge_base['abbreviations'])}")
        logger.info(f"  - Key terms: {len(knowledge_base['key_terms'])}")
        logger.info(f"  - URLs: {len(knowledge_base['urls'])}")
        
        return knowledge_base

# Test function
if __name__ == "__main__":
    # Mock data for testing
    mock_docs = [
        {
            'text': 'Machine Learning (ML) and Artificial Intelligence (AI) are transforming NLP.',
            'raw_text': 'Machine Learning (ML) and Artificial Intelligence (AI) are transforming Natural Language Processing (NLP).',
            'urls': ['https://example.com']
        }
    ]
    
    extractor = KnowledgeExtractor()
    kb = extractor.build_knowledge_base(mock_docs)
    
    print("\nKnowledge Base:")
    print(f"Abbreviations: {kb['abbreviations']}")
    print(f"Key terms: {kb['key_terms'][:10]}")
