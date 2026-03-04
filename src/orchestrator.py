from typing import TypedDict, List, Dict, Annotated
import operator
from langgraph.graph import StateGraph, END
from pathlib import Path
import json

from src.agents.document_parser import DocumentParser
from src.agents.knowledge_extractor import KnowledgeExtractor
from src.agents.llm_expansion_agent import LLMExpansionAgent
from src.agents.web_research_agent import WebResearchAgent
from src.agents.data_quality_agent import DataQualityAgent
from src.config import OUTPUT_DIR, MAX_TERMS_TO_SEARCH
from src.utils import setup_logger, save_json, print_banner, print_progress

logger = setup_logger(__name__)

# Define the state schema
class CPTCollectorState(TypedDict):
    """State for the CPT Data Collector workflow"""
    # Input
    slm_requirements: str
    input_documents: List[Dict]
    
    # Intermediate states
    parsed_documents: List[Dict]
    knowledge_base: Dict
    expanded_abbreviations: List[Dict]
    expanded_terms: List[Dict]
    web_research_results: List[Dict]
    document_url_content: List[Dict]
    
    # Final output
    raw_corpus: List[str]
    cleaned_corpus: List[str]
    corpus_metadata: Dict
    quality_analysis: Dict

class CPTDataCollector:
    """Main orchestrator for CPT data collection using LangGraph"""
    
    def __init__(self):
        # Initialize all agents
        self.doc_parser = DocumentParser()
        self.knowledge_extractor = KnowledgeExtractor()
        self.llm_agent = LLMExpansionAgent()
        self.web_agent = WebResearchAgent()
        self.quality_agent = DataQualityAgent()
        
        # Build the workflow graph
        self.workflow = self._build_workflow()
        self.app = self.workflow.compile()
        
        logger.info("CPTDataCollector initialized with all agents")
    
    def _build_workflow(self) -> StateGraph:
        """Build the LangGraph workflow"""
        workflow = StateGraph(CPTCollectorState)
        
        # Add nodes (each agent's processing step)
        workflow.add_node("parse_documents", self.parse_documents_node)
        workflow.add_node("extract_knowledge", self.extract_knowledge_node)
        workflow.add_node("expand_abbreviations", self.expand_abbreviations_node)
        workflow.add_node("expand_terms", self.expand_terms_node)
        workflow.add_node("research_web", self.research_web_node)
        workflow.add_node("extract_doc_urls", self.extract_doc_urls_node)
        workflow.add_node("assemble_corpus", self.assemble_corpus_node)
        workflow.add_node("quality_control", self.quality_control_node)
        workflow.add_node("finalize", self.finalize_node)
        
        # Define the workflow edges (linear pipeline)
        workflow.set_entry_point("parse_documents")
        workflow.add_edge("parse_documents", "extract_knowledge")
        workflow.add_edge("extract_knowledge", "expand_abbreviations")
        workflow.add_edge("expand_abbreviations", "expand_terms")
        workflow.add_edge("expand_terms", "research_web")
        workflow.add_edge("research_web", "extract_doc_urls")
        workflow.add_edge("extract_doc_urls", "assemble_corpus")
        workflow.add_edge("assemble_corpus", "quality_control")
        workflow.add_edge("quality_control", "finalize")
        workflow.add_edge("finalize", END)
        
        return workflow
    
    # Node implementations
    
    def parse_documents_node(self, state: CPTCollectorState) -> CPTCollectorState:
        """Parse all input documents"""
        print_banner("STEP 1: Parsing Documents")
        
        parsed_docs = self.doc_parser.parse_all_documents()
        
        state["parsed_documents"] = parsed_docs
        logger.info(f"Parsed {len(parsed_docs)} documents")
        
        return state
    
    def extract_knowledge_node(self, state: CPTCollectorState) -> CPTCollectorState:
        """Extract knowledge from parsed documents"""
        print_banner("STEP 2: Extracting Knowledge")
        
        kb = self.knowledge_extractor.build_knowledge_base(state["parsed_documents"])
        
        state["knowledge_base"] = kb
        logger.info(f"Built knowledge base with {len(kb['key_terms'])} terms")
        
        return state
    
    def expand_abbreviations_node(self, state: CPTCollectorState) -> CPTCollectorState:
        """Expand abbreviations using LLM"""
        print_banner("STEP 3: Expanding Abbreviations")
        
        abbreviations = state["knowledge_base"]["abbreviations"]
        expanded = self.llm_agent.expand_abbreviations_batch(
            abbreviations, 
            max_items=30
        )
        
        state["expanded_abbreviations"] = expanded
        logger.info(f"Expanded {len(expanded)} abbreviations")
        
        return state
    
    def expand_terms_node(self, state: CPTCollectorState) -> CPTCollectorState:
        """Expand key terms using LLM"""
        print_banner("STEP 4: Expanding Key Terms")
        
        terms = state["knowledge_base"]["key_terms"]
        snippets = state["knowledge_base"]["contextual_snippets"]
        
        expanded = self.llm_agent.expand_terms_batch(
            terms,
            contextual_snippets=snippets,
            max_items=MAX_TERMS_TO_SEARCH
        )
        
        state["expanded_terms"] = expanded
        logger.info(f"Expanded {len(expanded)} terms")
        
        return state
    
    def research_web_node(self, state: CPTCollectorState) -> CPTCollectorState:
        """Research key terms on the web"""
        print_banner("STEP 5: Web Research")
        
        # Get top terms for web research
        terms = state["knowledge_base"]["key_terms"][:MAX_TERMS_TO_SEARCH]
        
        # Infer domain context from SLM requirements
        domain_context = state.get("slm_requirements", "")[:100]
        
        web_content = self.web_agent.research_terms(
            terms,
            domain_context=domain_context,
            extract_top_n=3
        )
        
        state["web_research_results"] = web_content
        logger.info(f"Collected {len(web_content)} web articles")
        
        return state
    
    def extract_doc_urls_node(self, state: CPTCollectorState) -> CPTCollectorState:
        """Extract content from URLs found in documents"""
        print_banner("STEP 6: Extracting Document URLs")
        
        doc_urls = state["knowledge_base"]["urls"]
        
        url_content = self.web_agent.extract_from_document_urls(doc_urls)
        
        state["document_url_content"] = url_content
        logger.info(f"Extracted {len(url_content)} URL contents")
        
        return state
    
    def assemble_corpus_node(self, state: CPTCollectorState) -> CPTCollectorState:
        """Assemble raw corpus from all sources"""
        print_banner("STEP 7: Assembling Corpus")
        
        corpus = []
        
        # 1. Original document texts
        for doc in state["parsed_documents"]:
            corpus.append(doc["text"])
        
        # 2. Expanded abbreviations
        for abbrev in state["expanded_abbreviations"]:
            if "definition" in abbrev and abbrev["definition"]:
                text = f"{abbrev.get('full_form', abbrev['abbreviation'])}: {abbrev['definition']}"
                if "example" in abbrev and abbrev["example"]:
                    text += f" Example: {abbrev['example']}"
                corpus.append(text)
        
        # 3. Expanded terms
        for term in state["expanded_terms"]:
            if "definition" in term and term["definition"]:
                text = f"{term['term']}: {term['definition']}"
                if "example" in term and term["example"]:
                    text += f" {term['example']}"
                corpus.append(text)
        
        # 4. Web research results
        for article in state["web_research_results"]:
            corpus.append(article["text"])
        
        # 5. Document URL content
        for url_content in state["document_url_content"]:
            corpus.append(url_content["text"])
        
        state["raw_corpus"] = corpus
        logger.info(f"Assembled raw corpus: {len(corpus)} texts")
        
        return state
    
    def quality_control_node(self, state: CPTCollectorState) -> CPTCollectorState:
        """Apply quality control and cleaning"""
        print_banner("STEP 8: Quality Control")
        
        raw_corpus = state["raw_corpus"]
        
        # Clean and deduplicate
        cleaned_corpus = self.quality_agent.clean_corpus(raw_corpus)
        
        # Analyze quality
        quality_analysis = self.quality_agent.analyze_corpus_quality(cleaned_corpus)
        
        state["cleaned_corpus"] = cleaned_corpus
        state["quality_analysis"] = quality_analysis
        
        logger.info(f"Quality control complete: {len(cleaned_corpus)} texts")
        
        return state
    
    def finalize_node(self, state: CPTCollectorState) -> CPTCollectorState:
        """Finalize and prepare metadata"""
        print_banner("STEP 9: Finalizing Corpus")
        
        metadata = {
            "slm_requirements": state.get("slm_requirements", ""),
            "source_documents": len(state["parsed_documents"]),
            "abbreviations_expanded": len(state["expanded_abbreviations"]),
            "terms_expanded": len(state["expanded_terms"]),
            "web_articles": len(state["web_research_results"]),
            "document_urls": len(state["document_url_content"]),
            "raw_corpus_size": len(state["raw_corpus"]),
            "final_corpus_size": len(state["cleaned_corpus"]),
            "quality_metrics": state["quality_analysis"]
        }
        
        state["corpus_metadata"] = metadata
        
        logger.info("Corpus finalized")
        logger.info(f"  Final size: {metadata['final_corpus_size']} texts")
        logger.info(f"  Total words: {metadata['quality_metrics']['total_words']}")
        
        return state
    
    def run(self, slm_requirements: str = "") -> Dict:
        """Run the complete CPT data collection pipeline"""
        print_banner("CPT DATA COLLECTOR - Starting Pipeline")
        
        # Initial state
        initial_state = {
            "slm_requirements": slm_requirements,
            "input_documents": [],
            "parsed_documents": [],
            "knowledge_base": {},
            "expanded_abbreviations": [],
            "expanded_terms": [],
            "web_research_results": [],
            "document_url_content": [],
            "raw_corpus": [],
            "cleaned_corpus": [],
            "corpus_metadata": {},
            "quality_analysis": {}
        }
        
        # Run the workflow
        final_state = self.app.invoke(initial_state)
        
        # Save results
        self._save_results(final_state)
        
        print_banner("Pipeline Complete!")
        
        return final_state
    
    def _save_results(self, state: CPTCollectorState):
        """Save all results to files"""
        logger.info("Saving results...")
        
        # Save cleaned corpus as JSONL (standard training format)
        corpus_file = OUTPUT_DIR / "training_corpus.jsonl"
        with open(corpus_file, 'w', encoding='utf-8') as f:
            for i, text in enumerate(state["cleaned_corpus"]):
                json.dump({"id": i, "text": text}, f, ensure_ascii=False)
                f.write('\n')
        
        # Save as plain text
        corpus_txt = OUTPUT_DIR / "training_corpus.txt"
        with open(corpus_txt, 'w', encoding='utf-8') as f:
            f.write('\n\n---\n\n'.join(state["cleaned_corpus"]))
        
        # Save metadata
        save_json(state["corpus_metadata"], OUTPUT_DIR / "corpus_metadata.json")
        
        # Save knowledge base
        save_json(state["knowledge_base"], OUTPUT_DIR / "knowledge_base.json")
        
        # Save expanded abbreviations
        save_json(state["expanded_abbreviations"], OUTPUT_DIR / "expanded_abbreviations.json")
        
        # Save expanded terms
        save_json(state["expanded_terms"], OUTPUT_DIR / "expanded_terms.json")
        
        logger.info(f"Results saved to {OUTPUT_DIR}")
        logger.info(f"  - training_corpus.jsonl ({len(state['cleaned_corpus'])} texts)")
        logger.info(f"  - training_corpus.txt")
        logger.info(f"  - corpus_metadata.json")
        logger.info(f"  - knowledge_base.json")

# CLI interface
if __name__ == "__main__":
    import sys
    
    collector = CPTDataCollector()
    
    # Get SLM requirements from command line or use default
    slm_req = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "General domain understanding"
    
    print(f"\nSLM Requirements: {slm_req}\n")
    
    final_state = collector.run(slm_requirements=slm_req)
    
    print("\n" + "="*60)
    print("FINAL STATISTICS")
    print("="*60)
    print(f"Source Documents: {final_state['corpus_metadata']['source_documents']}")
    print(f"Abbreviations Expanded: {final_state['corpus_metadata']['abbreviations_expanded']}")
    print(f"Terms Expanded: {final_state['corpus_metadata']['terms_expanded']}")
    print(f"Web Articles: {final_state['corpus_metadata']['web_articles']}")
    print(f"Final Corpus Size: {final_state['corpus_metadata']['final_corpus_size']} texts")
    print(f"Total Words: {final_state['quality_analysis']['total_words']}")
    print(f"Average Quality Score: {final_state['quality_analysis']['avg_quality_score']:.2f}")
    print("="*60)
