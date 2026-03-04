#!/usr/bin/env python3
"""
CPT Data Collector - Main Entry Point

This script runs the complete CPT data collection pipeline for training Small Language Models.
"""

import sys
import argparse
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.orchestrator import CPTDataCollector
from src.utils import print_banner
from colorama import Fore, Style

def main():
    parser = argparse.ArgumentParser(
        description="CPT Data Collector - Collect high-quality training data for Small Language Models",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py "Build a medical domain SLM"
  python main.py "Create training data for legal document analysis"
  python main.py --requirements "Finance and accounting domain expert model"
  
The system will:
1. Parse all documents in data/input/
2. Extract domain knowledge and terminology
3. Expand abbreviations and key terms using Gemini
4. Research additional content from the web
5. Clean and deduplicate the corpus
6. Output training-ready data to data/output/
        """
    )
    
    parser.add_argument(
        'requirements',
        nargs='*',
        help='SLM requirements and domain description'
    )
    
    parser.add_argument(
        '--requirements',
        '-r',
        dest='requirements_arg',
        help='SLM requirements (alternative to positional argument)'
    )
    
    parser.add_argument(
        '--quick',
        '-q',
        action='store_true',
        help='Quick mode: limit API calls for testing'
    )
    
    parser.add_argument(
        '--verbose',
        '-v',
        action='store_true',
        help='Verbose output'
    )
    
    args = parser.parse_args()
    
    # Get requirements from either source
    if args.requirements_arg:
        slm_requirements = args.requirements_arg
    elif args.requirements:
        slm_requirements = ' '.join(args.requirements)
    else:
        slm_requirements = "General domain understanding and knowledge enhancement"
    
    # Print welcome banner
    print_banner("CPT DATA COLLECTOR")
    print(f"{Fore.CYAN}Building high-quality training corpus for Small Language Models{Style.RESET_ALL}\n")
    
    print(f"{Fore.GREEN}SLM Requirements:{Style.RESET_ALL}")
    print(f"  {slm_requirements}\n")
    
    if args.quick:
        print(f"{Fore.YELLOW}Running in QUICK MODE (limited API calls){Style.RESET_ALL}\n")
        # You can modify config here for quick mode
    
    # Check for input documents
    input_dir = Path("data/input")
    input_files = list(input_dir.glob("*.*"))
    
    if not input_files:
        print(f"{Fore.RED}WARNING: No documents found in data/input/{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}Please add some documents to data/input/ and try again{Style.RESET_ALL}")
        print(f"\nSupported formats: PDF, DOCX, TXT, MD, HTML\n")
        sys.exit(1)
    
    print(f"{Fore.GREEN}Found {len(input_files)} input documents{Style.RESET_ALL}\n")
    
    # Run the collector
    try:
        collector = CPTDataCollector()
        final_state = collector.run(slm_requirements=slm_requirements)
        
        # Print summary
        print(f"\n{Fore.GREEN}{'='*60}{Style.RESET_ALL}")
        print(f"{Fore.GREEN}SUCCESS! Corpus Generation Complete{Style.RESET_ALL}")
        print(f"{Fore.GREEN}{'='*60}{Style.RESET_ALL}\n")
        
        metadata = final_state['corpus_metadata']
        quality = final_state['quality_analysis']
        
        print(f"📊 {Fore.CYAN}Statistics:{Style.RESET_ALL}")
        print(f"   Source Documents:       {metadata['source_documents']}")
        print(f"   Abbreviations Expanded: {metadata['abbreviations_expanded']}")
        print(f"   Terms Expanded:         {metadata['terms_expanded']}")
        print(f"   Web Articles Collected: {metadata['web_articles']}")
        print(f"   Document URLs Extracted:{metadata['document_urls']}")
        print(f"   Raw Corpus Size:        {metadata['raw_corpus_size']} texts")
        print(f"   {Fore.GREEN}Final Corpus Size:      {metadata['final_corpus_size']} texts{Style.RESET_ALL}")
        
        print(f"\n📈 {Fore.CYAN}Quality Metrics:{Style.RESET_ALL}")
        print(f"   Total Words:            {quality['total_words']:,}")
        print(f"   Average Text Length:    {quality['avg_text_length']:.0f} words")
        print(f"   Average Quality Score:  {quality['avg_quality_score']:.2f}")
        print(f"   High Quality Texts:     {quality['high_quality_count']}")
        print(f"   Medium Quality Texts:   {quality['medium_quality_count']}")
        print(f"   Low Quality Texts:      {quality['low_quality_count']}")
        
        print(f"\n📁 {Fore.CYAN}Output Files:{Style.RESET_ALL}")
        print(f"   data/output/training_corpus.jsonl")
        print(f"   data/output/training_corpus.txt")
        print(f"   data/output/corpus_metadata.json")
        print(f"   data/output/knowledge_base.json")
        print(f"   data/output/expanded_abbreviations.json")
        print(f"   data/output/expanded_terms.json")
        
        print(f"\n{Fore.GREEN}✓ Your CPT training corpus is ready!{Style.RESET_ALL}")
        print(f"\n{Fore.YELLOW}Next step:{Style.RESET_ALL} Use training_corpus.jsonl for continued pre-training\n")
        
    except KeyboardInterrupt:
        print(f"\n\n{Fore.YELLOW}Interrupted by user{Style.RESET_ALL}")
        sys.exit(1)
    except Exception as e:
        print(f"\n{Fore.RED}Error: {e}{Style.RESET_ALL}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
