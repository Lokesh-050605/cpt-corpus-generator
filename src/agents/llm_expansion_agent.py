import time
from typing import List, Dict, Optional
import google.generativeai as genai
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.prompts import PromptTemplate

from src.config import GOOGLE_API_KEY, GEMINI_MODEL, TEMPERATURE, MAX_TOKENS
from src.utils import setup_logger

logger = setup_logger(__name__)

# Configure Gemini
genai.configure(api_key=GOOGLE_API_KEY)

class LLMExpansionAgent:
    """Agent for expanding knowledge using Gemini LLM"""
    
    def __init__(self):
        self.llm = ChatGoogleGenerativeAI(
            model=GEMINI_MODEL,
            temperature=TEMPERATURE,
            max_output_tokens=MAX_TOKENS,
            google_api_key=GOOGLE_API_KEY
        )
        logger.info(f"LLMExpansionAgent initialized with {GEMINI_MODEL}")
    
    def expand_abbreviation(self, abbreviation: str, context: str = "") -> Dict:
        """Generate detailed explanation for an abbreviation"""
        
        prompt = PromptTemplate(
            template="""You are a domain expert. Provide a clear, concise explanation for the abbreviation.

Abbreviation: {abbreviation}
Context: {context}

Provide:
1. Full form
2. Brief definition (2-3 sentences)
3. Domain/field it belongs to
4. A simple example of usage

Format as:
FULL_FORM: [full form]
DEFINITION: [definition]
DOMAIN: [domain]
EXAMPLE: [example]
""",
            input_variables=["abbreviation", "context"]
        )
        
        try:
            chain = prompt | self.llm
            response = chain.invoke({
                "abbreviation": abbreviation,
                "context": context[:500] if context else "General technical context"
            })
            
            content = response.content
            
            # Parse response
            result = {
                'abbreviation': abbreviation,
                'full_form': self._extract_field(content, 'FULL_FORM'),
                'definition': self._extract_field(content, 'DEFINITION'),
                'domain': self._extract_field(content, 'DOMAIN'),
                'example': self._extract_field(content, 'EXAMPLE'),
                'raw_response': content
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error expanding abbreviation {abbreviation}: {e}")
            return {
                'abbreviation': abbreviation,
                'error': str(e)
            }
    
    def generate_term_definition(self, term: str, context: str = "", 
                                domain_hint: str = "") -> Dict:
        """Generate comprehensive definition for a technical term"""
        
        prompt = PromptTemplate(
            template="""You are a domain expert. Provide a comprehensive explanation for the technical term.

Term: {term}
Domain: {domain}
Context: {context}

Provide:
1. Clear definition (2-3 sentences)
2. Key characteristics or features
3. Practical example or use case
4. Related terms (if any)

Format as:
DEFINITION: [definition]
CHARACTERISTICS: [key points]
EXAMPLE: [practical example]
RELATED: [related terms]
""",
            input_variables=["term", "domain", "context"]
        )
        
        try:
            chain = prompt | self.llm
            response = chain.invoke({
                "term": term,
                "domain": domain_hint or "Technical/General",
                "context": context[:500] if context else "General context"
            })
            
            content = response.content
            
            result = {
                'term': term,
                'definition': self._extract_field(content, 'DEFINITION'),
                'characteristics': self._extract_field(content, 'CHARACTERISTICS'),
                'example': self._extract_field(content, 'EXAMPLE'),
                'related_terms': self._extract_field(content, 'RELATED'),
                'raw_response': content
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error generating definition for {term}: {e}")
            return {
                'term': term,
                'error': str(e)
            }
    
    def expand_abbreviations_batch(self, abbreviations: Dict[str, str], 
                                  max_items: int = 50) -> List[Dict]:
        """Expand multiple abbreviations with rate limiting"""
        logger.info(f"Expanding {min(len(abbreviations), max_items)} abbreviations...")
        
        results = []
        items = list(abbreviations.items())[:max_items]
        
        for i, (abbr, expansion) in enumerate(items):
            logger.info(f"Processing {i+1}/{len(items)}: {abbr}")
            
            result = self.expand_abbreviation(abbr, expansion)
            results.append(result)
            
            # Rate limiting (avoid hitting API limits)
            if i < len(items) - 1:
                time.sleep(1)  # 1 second delay between requests
        
        logger.info(f"Completed expanding {len(results)} abbreviations")
        return results
    
    def expand_terms_batch(self, terms: List[str], contextual_snippets: Dict = None,
                          max_items: int = 50) -> List[Dict]:
        """Expand multiple terms with contextual information"""
        logger.info(f"Expanding {min(len(terms), max_items)} terms...")
        
        results = []
        terms = terms[:max_items]
        
        for i, term in enumerate(terms):
            logger.info(f"Processing {i+1}/{len(terms)}: {term}")
            
            # Get context if available
            context = ""
            if contextual_snippets and term in contextual_snippets:
                context = " ".join(contextual_snippets[term][:2])
            
            result = self.generate_term_definition(term, context)
            results.append(result)
            
            # Rate limiting
            if i < len(terms) - 1:
                time.sleep(1)
        
        logger.info(f"Completed expanding {len(results)} terms")
        return results
    
    def generate_domain_summary(self, knowledge_base: Dict, 
                               slm_requirements: str = "") -> str:
        """Generate a comprehensive domain summary"""
        
        prompt = PromptTemplate(
            template="""You are creating training data for a small language model (SLM) specializing in a specific domain.

SLM Requirements: {requirements}

Domain Knowledge:
- Key abbreviations: {abbreviations}
- Main topics: {topics}
- Key terms: {terms}

Generate a comprehensive domain summary that includes:
1. Domain overview (what this field is about)
2. Core concepts and their relationships
3. Important terminology and definitions
4. Typical use cases or applications

Write in a clear, educational style suitable for training data. Focus on accuracy and completeness.
""",
            input_variables=["requirements", "abbreviations", "topics", "terms"]
        )
        
        try:
            abbrev_sample = list(knowledge_base.get('abbreviations', {}).keys())[:10]
            terms_sample = knowledge_base.get('key_terms', [])[:15]
            
            chain = prompt | self.llm
            response = chain.invoke({
                "requirements": slm_requirements or "General domain understanding",
                "abbreviations": ", ".join(abbrev_sample),
                "topics": "See key terms",
                "terms": ", ".join(terms_sample)
            })
            
            return response.content
            
        except Exception as e:
            logger.error(f"Error generating domain summary: {e}")
            return ""
    
    def _extract_field(self, text: str, field_name: str) -> str:
        """Extract a specific field from formatted LLM response"""
        import re
        pattern = rf'{field_name}:\s*(.+?)(?=\n[A-Z_]+:|$)'
        match = re.search(pattern, text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return ""

# Test function
if __name__ == "__main__":
    agent = LLMExpansionAgent()
    
    # Test abbreviation expansion
    result = agent.expand_abbreviation("API", "Application Programming Interface")
    print("\nAbbreviation Expansion:")
    print(f"Full form: {result.get('full_form')}")
    print(f"Definition: {result.get('definition')}")
    
    # Test term definition
    result = agent.generate_term_definition("microservice", domain_hint="software architecture")
    print("\nTerm Definition:")
    print(f"Definition: {result.get('definition')}")
