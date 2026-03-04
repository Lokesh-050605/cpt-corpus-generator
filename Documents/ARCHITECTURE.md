# System Architecture

## 🏗️ High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     CPT Data Collector                       │
│                    (LangGraph Orchestrator)                  │
└─────────────────────────────────────────────────────────────┘
                            │
                            ├─── Input Documents (PDF, DOCX, TXT, MD, HTML)
                            │
        ┌───────────────────┴───────────────────┐
        │                                       │
   ┌────▼────┐                           ┌────▼────┐
   │ Parser  │                           │ Config  │
   │ Agent   │                           │  & Utils│
   └────┬────┘                           └─────────┘
        │
        ├─── Parsed Text & Metadata
        │
   ┌────▼──────────┐
   │  Knowledge    │
   │  Extractor    │───► Abbreviations, Terms, URLs, Concepts
   └────┬──────────┘
        │
        ├─── Knowledge Base
        │
   ┌────▼────────────┐
   │      LLM        │
   │   Expansion     │───► Gemini API Calls
   │     Agent       │     (Definitions & Explanations)
   └────┬────────────┘
        │
        ├─── Expanded Knowledge
        │
   ┌────▼────────────┐
   │      Web        │
   │   Research      │───► DuckDuckGo + Trafilatura
   │     Agent       │     (Search & Extract)
   └────┬────────────┘
        │
        ├─── Web Content
        │
   ┌────▼────────────┐
   │  Corpus         │
   │  Assembly       │───► Combine All Sources
   └────┬────────────┘
        │
        ├─── Raw Corpus
        │
   ┌────▼────────────┐
   │  Data Quality   │
   │     Agent       │───► Dedup, Filter, Score
   └────┬────────────┘
        │
        └─── Clean Corpus (JSONL + TXT)
```

## 🔄 Agent Workflow

```
State Flow Through LangGraph:
═══════════════════════════════

Initial State:
  ├─ slm_requirements: str
  ├─ input_documents: []
  └─ All other fields: empty

     ↓ Node 1: parse_documents

State After Parsing:
  ├─ parsed_documents: [Doc1, Doc2, ...]
  └─ Each doc has: {text, metadata, urls}

     ↓ Node 2: extract_knowledge

State After Extraction:
  ├─ knowledge_base: {
  │    abbreviations: {ABC: "Full Form"},
  │    key_terms: [term1, term2, ...],
  │    urls: [url1, url2, ...],
  │    contextual_snippets: {...}
  │  }

     ↓ Node 3: expand_abbreviations

State After Abbrev Expansion:
  ├─ expanded_abbreviations: [{
  │    abbreviation: "ML",
  │    full_form: "Machine Learning",
  │    definition: "...",
  │    example: "..."
  │  }, ...]

     ↓ Node 4: expand_terms

State After Term Expansion:
  ├─ expanded_terms: [{
  │    term: "algorithm",
  │    definition: "...",
  │    example: "..."
  │  }, ...]

     ↓ Node 5: research_web

State After Web Research:
  ├─ web_research_results: [{
  │    url: "...",
  │    text: "...",
  │    title: "..."
  │  }, ...]

     ↓ Node 6: extract_doc_urls

State After URL Extraction:
  ├─ document_url_content: [{
  │    url: "...",
  │    text: "..."
  │  }, ...]

     ↓ Node 7: assemble_corpus

State After Assembly:
  ├─ raw_corpus: [text1, text2, ...]
  │  (Combined from all sources)

     ↓ Node 8: quality_control

State After Quality Control:
  ├─ cleaned_corpus: [text1, text2, ...]
  ├─ quality_analysis: {
  │    total_texts: N,
  │    avg_quality_score: X,
  │    ...
  │  }

     ↓ Node 9: finalize

Final State:
  └─ corpus_metadata: {
       All statistics and metrics
     }
```

## 📦 Component Details

### 1. Document Parser Agent
**Responsibilities:**
- Multi-format document parsing
- Text extraction
- URL detection
- Metadata extraction

**Technologies:**
- PyPDF2 & pdfplumber (PDF)
- python-docx (DOCX)
- BeautifulSoup (HTML)
- Markdown library (MD)

**Output:**
```python
{
  'text': "cleaned text content",
  'metadata': {...},
  'urls': [...],
  'raw_text': "original text"
}
```

### 2. Knowledge Extractor Agent
**Responsibilities:**
- Abbreviation detection
- Technical term identification
- Domain concept extraction
- Contextual snippet extraction

**Techniques:**
- Regex patterns
- NLTK tokenization
- Frequency analysis
- Pattern matching

**Output:**
```python
{
  'abbreviations': {"ML": "Machine Learning"},
  'key_terms': ["algorithm", "model", ...],
  'urls': ["https://..."],
  'contextual_snippets': {
    "term": ["snippet1", "snippet2"]
  }
}
```

### 3. LLM Expansion Agent
**Responsibilities:**
- Generate definitions
- Expand abbreviations
- Create explanations
- Provide examples

**Technology:**
- Google Gemini 1.5 Flash
- LangChain integration
- Custom prompts

**Rate Limiting:**
- 1 second delay between calls
- Batch processing
- Max 50 items per run

**Output:**
```python
{
  'term': "algorithm",
  'definition': "A set of rules...",
  'characteristics': "...",
  'example': "...",
  'related_terms': "..."
}
```

### 4. Web Research Agent
**Responsibilities:**
- Term-based web search
- Content extraction
- URL processing
- Relevance filtering

**Technologies:**
- DuckDuckGo Search API
- Trafilatura (content extraction)
- Requests library

**Rate Limiting:**
- 2 second delay between searches
- 1 second delay between extractions
- Max 5 results per query

**Output:**
```python
{
  'url': "https://...",
  'text': "extracted content",
  'title': "Page Title",
  'word_count': 1234,
  'domain': "example.com"
}
```

### 5. Data Quality Agent
**Responsibilities:**
- Exact deduplication (hash-based)
- Near-duplicate removal (similarity)
- Quality scoring
- Length filtering
- Noise removal

**Metrics:**
- Jaccard similarity
- Quality score (0-1)
- Text statistics

**Filters:**
- Min length: 100 chars
- Max length: 10,000 chars
- Similarity threshold: 0.85
- Quality threshold: 0.6

**Output:**
- Clean, deduplicated corpus
- Quality analysis report

## 🔐 Data Flow

```
Documents → Text → Knowledge → Definitions → Web Data → Assembly → Quality → Corpus
   ↓         ↓         ↓            ↓            ↓          ↓          ↓         ↓
  PDF      Clean    Abbrevs     Gemini API   DuckDuckGo  Combine   Filter    JSONL
  DOCX     Text     Terms       Expansions    Trafilatura  All     Dedup      TXT
  TXT      URLs     Concepts                              Sources  Score
  MD       Metadata
  HTML
```

## 💾 Storage Structure

```
cpt_data_collector/
├── data/
│   ├── input/              # User documents
│   │   ├── doc1.pdf
│   │   ├── doc2.docx
│   │   └── doc3.md
│   │
│   ├── output/             # Generated corpus
│   │   ├── training_corpus.jsonl    ← Main output
│   │   ├── training_corpus.txt
│   │   ├── corpus_metadata.json
│   │   ├── knowledge_base.json
│   │   ├── expanded_abbreviations.json
│   │   └── expanded_terms.json
│   │
│   └── cache/              # Temporary files
│
├── logs/                   # Application logs
│   └── cpt_collector.log
│
└── src/                    # Source code
    ├── config.py           # Configuration
    ├── utils.py            # Utilities
    ├── orchestrator.py     # Main workflow
    └── agents/             # All agents
```

## 🔄 State Management

LangGraph manages state through a TypedDict:

```python
class CPTCollectorState(TypedDict):
    # Input
    slm_requirements: str
    input_documents: List[Dict]
    
    # Processing stages
    parsed_documents: List[Dict]
    knowledge_base: Dict
    expanded_abbreviations: List[Dict]
    expanded_terms: List[Dict]
    web_research_results: List[Dict]
    document_url_content: List[Dict]
    
    # Output
    raw_corpus: List[str]
    cleaned_corpus: List[str]
    corpus_metadata: Dict
    quality_analysis: Dict
```

Each node receives state, processes it, and returns updated state.

## ⚙️ Configuration System

```python
# From .env
GOOGLE_API_KEY          → Gemini authentication
MAX_WEB_RESULTS         → Results per search query
MAX_TERMS_TO_SEARCH     → Number of terms to research
CHUNK_SIZE              → Text chunking size
QUALITY_THRESHOLD       → Minimum quality score

# Hardcoded in config.py
GEMINI_MODEL            → "gemini-2.5-flash-lite"
TEMPERATURE             → 0.3
SUPPORTED_FORMATS       → ['.pdf', '.docx', ...]
DEDUP_THRESHOLD         → 0.85
```

## 🚦 Error Handling

Each agent implements try-catch blocks:

```python
try:
    # Agent operation
    result = process_data()
except Exception as e:
    logger.error(f"Error: {e}")
    return fallback_value
```

The workflow continues even if individual operations fail.

## 📊 Monitoring & Logging

**Log Levels:**
- INFO: Progress updates
- WARNING: Non-critical issues
- ERROR: Operation failures

**Progress Tracking:**
- Console: Colored output with progress bars
- File: Detailed logs in logs/ directory
- Metrics: Quality analysis in output files

## 🔌 External Dependencies

**Required APIs:**
- Google Gemini (free tier: 60/min, 1500/day)

**Free Services:**
- DuckDuckGo (unlimited searches)
- Trafilatura (local extraction)

**No External Storage:**
- Everything runs locally
- No cloud storage
- No external databases

## 🎯 Optimization Points

**Speed:**
- Parallel document parsing
- Batch API calls
- Cached results

**Quality:**
- Multi-pass filtering
- Similarity-based deduplication
- Quality scoring system

**Cost:**
- Free tier only
- Rate limiting
- Efficient API usage

## 🔄 Extensibility

**Add New Agent:**
1. Create in `src/agents/`
2. Import in `orchestrator.py`
3. Add node to workflow
4. Connect with edges

**Add New Document Type:**
1. Add parser in `DocumentParser`
2. Update `SUPPORTED_FORMATS`
3. Test with sample file

**Custom Quality Metrics:**
1. Modify `DataQualityAgent`
2. Add new scoring functions
3. Update thresholds
