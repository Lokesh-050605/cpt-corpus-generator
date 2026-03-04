# CPT Data Collector

An intelligent agentic system for collecting high-quality training data for Continued Pre-Training (CPT) of Small Language Models (SLMs). Built with LangGraph, LangChain, and Google Gemini.

## 🎯 What It Does

This system automatically collects, processes, and curates domain-specific training data for SLMs (< 3B parameters) by:

1. **Parsing Documents** - Extracts text from PDF, DOCX, TXT, MD, HTML files
2. **Knowledge Extraction** - Identifies abbreviations, technical terms, and key concepts
3. **LLM Enhancement** - Uses Gemini to expand abbreviations and define technical terms
4. **Web Research** - Searches and extracts relevant content from the web
5. **Quality Control** - Deduplicates and filters for high-quality training data
6. **Corpus Generation** - Outputs training-ready JSONL and TXT files

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- Google API key (free tier available)
- Internet connection

### Installation

1. **Clone/Download this project**
```bash
cd cpt_data_collector
```

2. **Run setup script**
```bash
chmod +x setup.sh
./setup.sh
```

3. **Get your Google API Key**
   - Visit: https://makersuite.google.com/app/apikey
   - Create a free API key
   - Copy the key

4. **Configure environment**
```bash
# Edit .env file
nano .env

# Add your API key:
GOOGLE_API_KEY=your_actual_api_key_here
```

5. **Add your documents**
```bash
# Place your documents in the input folder
cp /path/to/your/documents/* data/input/
```

Supported formats: `.pdf`, `.docx`, `.txt`, `.md`, `.html`

### Usage

**Basic usage:**
```bash
source venv/bin/activate
python main.py "Build a medical terminology expert SLM"
```

**With specific requirements:**
```bash
python main.py "Create training data for legal document analysis focusing on contract law"
```

**Quick test mode:**
```bash
python main.py --quick "Test the system"
```

## 📂 Project Structure

```
cpt_data_collector/
├── main.py                    # Main entry point
├── setup.sh                   # Setup script
├── requirements.txt           # Python dependencies
├── .env.example              # Environment template
├── src/
│   ├── config.py             # Configuration
│   ├── utils.py              # Utility functions
│   ├── orchestrator.py       # LangGraph workflow
│   └── agents/
│       ├── document_parser.py       # Document parsing
│       ├── knowledge_extractor.py   # Knowledge extraction
│       ├── llm_expansion_agent.py   # LLM-based expansion
│       ├── web_research_agent.py    # Web search & extraction
│       └── data_quality_agent.py    # Quality control
├── data/
│   ├── input/                # Place your documents here
│   ├── output/              # Generated corpus
│   └── cache/               # Temporary files
└── logs/                    # Log files
```

## 🔧 Configuration

Edit `.env` file to customize:

```bash
GOOGLE_API_KEY=your_key_here
MAX_WEB_RESULTS=5           # Results per search query
MAX_TERMS_TO_SEARCH=50      # Number of terms to research
CHUNK_SIZE=1000             # Text chunk size
QUALITY_THRESHOLD=0.6       # Minimum quality score
```

## 📊 Output Files

After running, check `data/output/`:

- **training_corpus.jsonl** - Training data in JSONL format (recommended)
- **training_corpus.txt** - Plain text format
- **corpus_metadata.json** - Statistics and metadata
- **knowledge_base.json** - Extracted knowledge
- **expanded_abbreviations.json** - LLM-expanded abbreviations
- **expanded_terms.json** - LLM-expanded terms

## 🎨 Features

### Multi-Format Document Parsing
- PDF (using pdfplumber and PyPDF2)
- Word Documents (DOCX)
- Plain Text (TXT)
- Markdown (MD)
- HTML

### Intelligent Knowledge Extraction
- Automatic abbreviation detection
- Technical term identification
- Contextual snippet extraction
- Domain concept categorization

### LLM-Powered Enhancement
- Abbreviation expansion with context
- Technical term definitions
- Domain-specific explanations
- Usage examples

### Web Research
- DuckDuckGo search integration
- Trafilatura content extraction
- URL extraction from documents
- Relevance filtering

### Quality Control
- Exact duplicate removal
- Near-duplicate detection (Jaccard similarity)
- Quality scoring system
- Length filtering
- Noise removal

## 🔄 Workflow

```
Input Documents
       ↓
1. Document Parsing
   → Extract text from multiple formats
       ↓
2. Knowledge Extraction
   → Find abbreviations, terms, URLs
       ↓
3. Abbreviation Expansion (Gemini)
   → Generate definitions
       ↓
4. Term Expansion (Gemini)
   → Create explanations
       ↓
5. Web Research
   → Search and extract content
       ↓
6. URL Extraction
   → Process document links
       ↓
7. Corpus Assembly
   → Combine all sources
       ↓
8. Quality Control
   → Deduplicate and filter
       ↓
9. Final Corpus
   → JSONL + TXT output
```

## 💡 Examples

### Example 1: Medical Domain
```bash
python main.py "Create training data for medical terminology and clinical documentation"
```

### Example 2: Legal Domain
```bash
python main.py "Build corpus for legal contract analysis and case law understanding"
```

### Example 3: Technical Domain
```bash
python main.py "Generate data for software engineering and cloud computing concepts"
```

## 🐛 Troubleshooting

### "GOOGLE_API_KEY not found"
- Make sure you created `.env` file from `.env.example`
- Add your actual API key without quotes

### "No documents found"
- Place documents in `data/input/` folder
- Check file extensions are supported

### Import errors
- Activate virtual environment: `source venv/bin/activate`
- Reinstall: `pip install -r requirements.txt`

### API rate limits
- Free tier: 60 requests per minute
- Add delays in config if needed
- Use `--quick` mode for testing

## 📈 Quality Metrics

The system provides detailed quality analysis:

- **Total Words**: Size of corpus
- **Average Quality Score**: 0-1 scale
- **High/Medium/Low Quality**: Distribution
- **Unique Vocabulary**: Number of unique terms
- **Deduplication Rate**: Removed duplicates

## 🔐 Privacy & Security

- All processing happens locally
- Only LLM calls go to Google (Gemini)
- Web searches use DuckDuckGo (no tracking)
- No data is stored externally

## 🚦 Performance

Typical processing times (depends on content):
- Document parsing: ~1 second per file
- Knowledge extraction: ~5-10 seconds
- LLM expansion: ~1-2 seconds per term
- Web research: ~2-3 seconds per query
- Quality control: ~10-30 seconds

For 10 documents + 50 terms:
- **Total time**: ~10-15 minutes
- **API calls**: ~100-150 requests

## 📝 Best Practices

1. **Start Small**: Test with 2-3 documents first
2. **Quality Over Quantity**: Better to have 1000 high-quality texts than 10,000 poor ones
3. **Domain Focus**: Use documents specific to your target domain
4. **Review Output**: Check `corpus_metadata.json` for quality metrics
5. **Iterative Refinement**: Run multiple times with different document sets

## 🤝 Contributing

This is a template/starter project. Feel free to:
- Add new document parsers
- Implement additional agents
- Enhance quality metrics
- Improve LLM prompts

## 📄 License

MIT License - feel free to use and modify

## 🙏 Acknowledgments

Built with:
- LangChain & LangGraph
- Google Gemini
- DuckDuckGo Search
- Trafilatura
- And many other open-source libraries

## 📧 Support

For issues:
1. Check troubleshooting section
2. Review logs in `logs/` folder
3. Ensure all dependencies installed
4. Verify API key is valid

---

**Happy CPT Training! 🚀**
