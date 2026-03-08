import time
import requests
from typing import List, Dict, Optional
from duckduckgo_search import DDGS
import trafilatura
from urllib.parse import urlparse

from src.config import MAX_WEB_RESULTS, USER_AGENT, REQUEST_TIMEOUT
from src.utils import setup_logger, clean_text

logger = setup_logger(__name__)

class WebResearchAgent:
    """Agent for web searching and content extraction"""
    
    def __init__(self, max_results: int = MAX_WEB_RESULTS):
        self.max_results = max_results
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': USER_AGENT})
        logger.info(f"WebResearchAgent initialized (max results: {max_results})")
    
    def search_term(self, term: str, domain_context: str = "") -> List[Dict]:
        """Search for a term and return results"""
        logger.info(f"Searching for: {term}")
        
        # Construct search query
        query = f"{term} {domain_context}".strip()
        
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(
                    query, 
                    max_results=self.max_results,
                    region='wt-wt',  # Worldwide
                    safesearch='moderate'
                ))
            
            formatted_results = []
            for result in results:
                formatted_results.append({
                    'title': result.get('title', ''),
                    'url': result.get('href', ''),
                    'snippet': result.get('body', ''),
                    'term': term
                })
            
            logger.info(f"Found {len(formatted_results)} results for '{term}'")
            return formatted_results
            
        except Exception as e:
            logger.error(f"Search failed for '{term}': {e}")
            return []
    
    def search_multiple_terms(self, terms: List[str], 
                             domain_context: str = "",
                             delay: float = 2.0) -> Dict[str, List[Dict]]:
        """Search for multiple terms with rate limiting"""
        logger.info(f"Searching for {len(terms)} terms...")
        
        all_results = {}
        
        for i, term in enumerate(terms):
            results = self.search_term(term, domain_context)
            all_results[term] = results
            
            # Progress
            logger.info(f"Progress: {i+1}/{len(terms)}")
            
            # Rate limiting
            if i < len(terms) - 1:
                time.sleep(delay)
        
        total_results = sum(len(results) for results in all_results.values())
        logger.info(f"Completed searches. Total results: {total_results}")
        
        return all_results
    
    def extract_content_from_url(self, url: str) -> Optional[Dict]:
        """Extract clean text content from a URL"""
        logger.info(f"Extracting content from: {url}")
        
        try:
            # Download the page
            downloaded = trafilatura.fetch_url(url)
            
            if not downloaded:
                logger.warning(f"Failed to download: {url}")
                return None
            
            # Extract main content
            text = trafilatura.extract(
                downloaded,
                include_comments=False,
                include_tables=True,
                no_fallback=False
            )
            
            if not text or len(text) < 100:
                logger.warning(f"Insufficient content from: {url}")
                return None
            
            # Extract metadata
            metadata = trafilatura.extract_metadata(downloaded)
            
            result = {
                'url': url,
                'text': clean_text(text),
                'title': metadata.title if metadata else '',
                'author': metadata.author if metadata else '',
                'date': metadata.date if metadata else '',
                'domain': urlparse(url).netloc,
                'word_count': len(text.split())
            }
            
            logger.info(f"Extracted {result['word_count']} words from {url}")
            return result
            
        except Exception as e:
            logger.error(f"Error extracting from {url}: {e}")
            return None
    
    def extract_from_urls(self, urls: List[str], 
                         delay: float = 1.0) -> List[Dict]:
        """Extract content from multiple URLs"""
        logger.info(f"Extracting content from {len(urls)} URLs...")
        
        results = []
        
        for i, url in enumerate(urls):
            content = self.extract_content_from_url(url)
            
            if content:
                results.append(content)
            
            logger.info(f"Progress: {i+1}/{len(urls)}")
            
            # Rate limiting
            if i < len(urls) - 1:
                time.sleep(delay)
        
        logger.info(f"Successfully extracted {len(results)}/{len(urls)} URLs")
        return results
    
    def research_terms(self, terms: List[str], 
                      domain_context: str = "",
                      extract_top_n: int = 3) -> List[Dict]:
        """Complete research pipeline: search + extract"""
        logger.info(f"Starting research for {len(terms)} terms...")
        
        # Step 1: Search for all terms
        search_results = self.search_multiple_terms(terms, domain_context)
        
        # Step 2: Collect unique URLs from top results
        urls_to_extract = set()
        for term, results in search_results.items():
            for result in results[:extract_top_n]:
                urls_to_extract.add(result['url'])
        
        logger.info(f"Collected {len(urls_to_extract)} unique URLs to extract")
        
        # Step 3: Extract content from URLs
        extracted_content = self.extract_from_urls(list(urls_to_extract))
        
        return extracted_content
    
    def extract_from_document_urls(self, urls: List[str]) -> List[Dict]:
        """Extract content from URLs found in documents"""
        logger.info(f"Extracting from {len(urls)} document URLs...")
        
        # Filter valid URLs
        valid_urls = []
        for url in urls:
            try:
                parsed = urlparse(url)
                if parsed.scheme in ['http', 'https'] and parsed.netloc:
                    valid_urls.append(url)
            except:
                continue
        
        logger.info(f"Found {len(valid_urls)} valid URLs")
        
        return self.extract_from_urls(valid_urls[:50])  # Limit to 50 URLs
    
    def get_domain_resources(self, domain_name: str, num_results: int = 10) -> List[Dict]:
        """Search for general domain resources"""
        logger.info(f"Searching for {domain_name} resources...")
        
        queries = [
            f"{domain_name} tutorial",
            f"{domain_name} documentation",
            f"{domain_name} guide",
            f"{domain_name} fundamentals"
        ]
        
        all_urls = set()
        
        for query in queries:
            try:
                with DDGS() as ddgs:
                    results = list(ddgs.text(query, max_results=num_results))
                
                for result in results:
                    all_urls.add(result.get('href', ''))
                
                time.sleep(2)
                
            except Exception as e:
                logger.error(f"Error searching for '{query}': {e}")
        
        logger.info(f"Found {len(all_urls)} domain resources")
        
        # Extract content from top URLs
        return self.extract_from_urls(list(all_urls)[:20])

# Test function
if __name__ == "__main__":
    agent = WebResearchAgent(max_results=3)
    
    # Test search
    results = agent.search_term("machine learning", "artificial intelligence")
    print(f"\nSearch Results: {len(results)}")
    for r in results:
        print(f"  - {r['title']}")
    
    # Test extraction
    if results:
        content = agent.extract_content_from_url(results[0]['url'])
        if content:
            print(f"\nExtracted Content:")
            print(f"  Title: {content['title']}")
            print(f"  Words: {content['word_count']}")
