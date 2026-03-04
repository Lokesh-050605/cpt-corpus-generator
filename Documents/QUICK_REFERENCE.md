# CPT Data Collector - Quick Reference

## 🚀 Quick Commands

```bash
# Setup (first time only)
./setup.sh

# Activate environment
source venv/bin/activate

# Basic run
python main.py "Your SLM requirements"

# Full run with specific domain
python main.py "Build medical domain expert for clinical documentation"

# Quick test
python main.py --quick "Test run"

# Verbose output
python main.py --verbose "Detailed logging"
```

## 📁 File Locations

```
Input:  data/input/      ← Put your documents here
Output: data/output/     ← Get your corpus here
Logs:   logs/            ← Check for errors
Config: .env             ← API key and settings
```

## 🔑 Environment Variables (.env)

```bash
GOOGLE_API_KEY=your_key_here          # Required
MAX_WEB_RESULTS=5                     # Results per search
MAX_TERMS_TO_SEARCH=50                # Terms to research
CHUNK_SIZE=1000                       # Text chunk size
QUALITY_THRESHOLD=0.6                 # Min quality (0-1)
```

## 📊 Output Files

| File | Purpose |
|------|---------|
| training_corpus.jsonl | Main training data (use this!) |
| training_corpus.txt | Plain text version |
| corpus_metadata.json | Statistics and metrics |
| knowledge_base.json | Extracted knowledge |
| expanded_abbreviations.json | LLM expansions |
| expanded_terms.json | Term definitions |

## 🎯 Typical Workflow

1. **Prepare**
   ```bash
   cp /path/to/docs/* data/input/
   source venv/bin/activate
   ```

2. **Run**
   ```bash
   python main.py "Your requirements"
   ```

3. **Check**
   ```bash
   cat data/output/corpus_metadata.json
   head data/output/training_corpus.txt
   ```

4. **Use**
   ```bash
   # Feed to your SLM training pipeline
   your_trainer --data data/output/training_corpus.jsonl
   ```

## 🔧 Common Tasks

### Add New Documents
```bash
cp new_doc.pdf data/input/
python main.py "Updated requirements"
```

### Clear Output
```bash
rm -rf data/output/*
python main.py "Fresh run"
```

### Check Quality
```python
import json
meta = json.load(open('data/output/corpus_metadata.json'))
print(f"Quality: {meta['quality_metrics']['avg_quality_score']:.2f}")
print(f"Words: {meta['quality_metrics']['total_words']:,}")
```

### Merge Multiple Runs
```bash
cat data/output/run1/training_corpus.jsonl \
    data/output/run2/training_corpus.jsonl \
    > merged_corpus.jsonl
```

## ⚡ Performance Tips

### Faster Processing
```bash
# Reduce terms
MAX_TERMS_TO_SEARCH=20

# Fewer web results
MAX_WEB_RESULTS=3

# Use quick mode
python main.py --quick "Test"
```

### Better Quality
```bash
# Higher threshold
QUALITY_THRESHOLD=0.7

# More research
MAX_TERMS_TO_SEARCH=100
MAX_WEB_RESULTS=10
```

## 🐛 Quick Fixes

**API Key Error**
```bash
echo "GOOGLE_API_KEY=your_key" > .env
```

**No Documents**
```bash
ls data/input/  # Check files exist
```

**Import Errors**
```bash
source venv/bin/activate
pip install -r requirements.txt
```

**Rate Limits**
```bash
# Wait 1 minute or reduce MAX_TERMS_TO_SEARCH
```

## 📈 Quality Metrics

| Metric | Good | Excellent |
|--------|------|-----------|
| Avg Quality Score | > 0.6 | > 0.8 |
| High Quality % | > 50% | > 70% |
| Unique Terms | > 1000 | > 5000 |
| Total Words | > 10K | > 50K |

## 🎨 Example Use Cases

**Medical Domain**
```bash
python main.py "Medical diagnosis and clinical terminology expert"
```

**Legal Domain**
```bash
python main.py "Contract analysis and legal document understanding"
```

**Technical Domain**
```bash
python main.py "Software engineering and cloud computing expert"
```

**Finance Domain**
```bash
python main.py "Financial analysis and accounting terminology"
```

## 🔗 Useful Links

- Gemini API: https://makersuite.google.com/app/apikey
- LangChain Docs: https://python.langchain.com/
- LangGraph Guide: https://github.com/langchain-ai/langgraph

## 💡 Pro Tips

1. **Start Small**: Test with 2-3 docs first
2. **Quality First**: Better 1K good texts than 10K poor ones
3. **Domain Focus**: Use specific, domain-relevant documents
4. **Iterate**: Run multiple times, merge outputs
5. **Monitor**: Check metadata after each run
6. **Dedupe**: System handles it, but review if merging runs

## 🎓 Training Your SLM

After generating corpus:

```bash
# Example with Hugging Face
from datasets import load_dataset

dataset = load_dataset('json', 
                       data_files='data/output/training_corpus.jsonl')

# Then use with your trainer
```

## 📝 Notes

- Free Gemini tier: 60 req/min, 1500/day
- Web search is unlimited (DuckDuckGo)
- Processing time: ~10-15 min for 10 docs
- Larger runs: Plan for ~1 hour per 100 docs

## ✅ Checklist

- [ ] Virtual environment activated
- [ ] .env file configured
- [ ] Documents in data/input/
- [ ] Requirements clearly defined
- [ ] Output directory empty (if fresh run)
- [ ] Internet connection active

---

**Need detailed help?** See SETUP_GUIDE.md and README.md
