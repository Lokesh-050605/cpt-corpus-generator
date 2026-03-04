# CPT Data Collector - Complete Setup Guide

## 📋 Prerequisites Checklist

Before starting, ensure you have:
- [ ] Python 3.8 or higher installed
- [ ] Internet connection
- [ ] Terminal/Command line access
- [ ] Google account (for Gemini API)

## 🔧 Step-by-Step Setup

### Step 1: Verify Python Installation

```bash
python3 --version
```

You should see Python 3.8.x or higher. If not, install Python:
- **Ubuntu/Debian**: `sudo apt install python3 python3-pip python3-venv`
- **macOS**: `brew install python3`
- **Windows**: Download from https://python.org

### Step 2: Navigate to Project Directory

```bash
cd /path/to/cpt_data_collector
```

### Step 3: Run Setup Script

**On Linux/macOS:**
```bash
chmod +x setup.sh
./setup.sh
```

**On Windows:**
```bash
# Use Git Bash or WSL
bash setup.sh

# Or manually:
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

The setup script will:
- ✓ Check Python version
- ✓ Create virtual environment
- ✓ Install all dependencies
- ✓ Download NLTK data
- ✓ Create necessary directories
- ✓ Copy .env template

### Step 4: Get Google Gemini API Key

1. Go to: https://makersuite.google.com/app/apikey
2. Sign in with your Google account
3. Click "Create API Key"
4. Copy the generated key

**Free Tier Limits:**
- 60 requests per minute
- 1,500 requests per day
- Perfect for this project!

### Step 5: Configure Environment

```bash
# Open .env file
nano .env  # or use any text editor

# Add your API key:
GOOGLE_API_KEY=AIzaSyD...your_actual_key_here

# Optional: Adjust settings
MAX_WEB_RESULTS=5
MAX_TERMS_TO_SEARCH=50
QUALITY_THRESHOLD=0.6
```

Save and close the file.

### Step 6: Add Your Documents

```bash
# Create some sample documents or copy your own
cp /path/to/your/docs/* data/input/

# Or use the provided sample
ls data/input/
# You should see: sample_ml_document.md
```

**Supported formats:**
- PDF files (.pdf)
- Word documents (.docx)
- Plain text (.txt)
- Markdown (.md)
- HTML files (.html)

### Step 7: Activate Virtual Environment

```bash
# On Linux/macOS:
source venv/bin/activate

# On Windows:
venv\Scripts\activate

# You should see (venv) in your prompt
```

### Step 8: Test the System

```bash
# Quick test with sample document
python main.py --quick "Test ML domain understanding"
```

This will:
- Parse sample document
- Extract 10-15 terms
- Make ~20-30 API calls
- Take ~2-3 minutes
- Generate output in data/output/

### Step 9: Check Output

```bash
ls -lh data/output/

# You should see:
# training_corpus.jsonl
# training_corpus.txt
# corpus_metadata.json
# knowledge_base.json
# expanded_abbreviations.json
# expanded_terms.json
```

### Step 10: Review Results

```bash
# Check metadata
cat data/output/corpus_metadata.json

# Preview corpus
head -n 20 data/output/training_corpus.txt

# Check quality metrics
python3 << EOF
import json
with open('data/output/corpus_metadata.json') as f:
    meta = json.load(f)
    print(f"Final corpus size: {meta['final_corpus_size']} texts")
    print(f"Total words: {meta['quality_metrics']['total_words']:,}")
    print(f"Avg quality: {meta['quality_metrics']['avg_quality_score']:.2f}")
EOF
```

## 🎯 Full Production Run

Once testing works, run a full collection:

```bash
# Add your real documents
cp /path/to/domain/documents/* data/input/

# Run with specific requirements
python main.py "Build a comprehensive medical terminology SLM focusing on clinical documentation and diagnostic procedures"
```

This will:
- Process all documents
- Expand 50+ terms
- Search 50+ web queries
- Take 10-15 minutes
- Make 100-200 API calls

## ⚙️ Configuration Options

### Adjusting Processing Speed

Edit `.env` to control processing:

```bash
# Process fewer terms (faster, less comprehensive)
MAX_TERMS_TO_SEARCH=20

# Get fewer web results (faster)
MAX_WEB_RESULTS=3

# Lower quality threshold (more data, potentially lower quality)
QUALITY_THRESHOLD=0.5
```

### Adding Rate Limiting

If you hit API limits, modify `src/agents/llm_expansion_agent.py`:

```python
# Line ~95 and ~135, increase sleep time:
time.sleep(2)  # Change from 1 to 2 seconds
```

## 🔍 Troubleshooting

### Issue: "ModuleNotFoundError"
**Solution:**
```bash
source venv/bin/activate
pip install -r requirements.txt
```

### Issue: "GOOGLE_API_KEY not found"
**Solution:**
```bash
# Check .env file exists
ls -la .env

# Verify key is set
cat .env | grep GOOGLE_API_KEY

# Make sure no quotes around key
# Wrong: GOOGLE_API_KEY="AIzaSy..."
# Right: GOOGLE_API_KEY=AIzaSy...
```

### Issue: "No documents found"
**Solution:**
```bash
# Check input directory
ls -la data/input/

# Ensure files have correct extensions
# Rename if needed:
mv document.PDF document.pdf
```

### Issue: SSL Certificate Error
**Solution:**
```bash
# Add to your script:
export PYTHONHTTPSVERIFY=0

# Or install certificates:
pip install --upgrade certifi
```

### Issue: Rate Limit Errors
**Solution:**
```bash
# Wait and retry, or
# Reduce MAX_TERMS_TO_SEARCH in .env
# Increase sleep delays in agents
```

## 📊 Understanding Output

### training_corpus.jsonl
```json
{"id": 0, "text": "Machine Learning (ML) is..."}
{"id": 1, "text": "Supervised learning is..."}
```
Use this for training your SLM.

### corpus_metadata.json
```json
{
  "final_corpus_size": 145,
  "total_words": 52341,
  "quality_metrics": {
    "avg_quality_score": 0.78,
    "high_quality_count": 98
  }
}
```
Statistics about your corpus.

### knowledge_base.json
```json
{
  "abbreviations": {"ML": "Machine Learning"},
  "key_terms": ["algorithm", "neural network"],
  "urls": ["https://tensorflow.org"]
}
```
Extracted domain knowledge.

## 🚀 Next Steps

After successful setup:

1. **Prepare Domain Documents**
   - Collect 10-50 high-quality documents
   - Ensure they're domain-specific
   - Mix different formats

2. **Run Collection**
   - Use descriptive SLM requirements
   - Monitor the process
   - Check quality metrics

3. **Use the Corpus**
   - Feed `training_corpus.jsonl` to your training pipeline
   - Combine with other datasets if needed
   - Apply domain-specific post-processing

4. **Iterate**
   - Run multiple times with different docs
   - Merge corpora
   - Deduplicate across runs

## 💡 Advanced Usage

### Running on Server
```bash
# Run in background
nohup python main.py "Your requirements" > output.log 2>&1 &

# Check progress
tail -f output.log
```

### Batch Processing
```python
# Create custom script
from src.orchestrator import CPTDataCollector

domains = [
    "medical diagnosis",
    "legal contracts",
    "financial analysis"
]

for domain in domains:
    collector = CPTDataCollector()
    collector.run(slm_requirements=f"Build {domain} expert")
```

### Custom Agents
```python
# Add your own agent in src/agents/
# Import in orchestrator.py
# Add to workflow graph
```

## 📞 Getting Help

If you're stuck:

1. Check logs: `cat logs/*.log`
2. Verify environment: `python main.py --verbose`
3. Test components individually (see agent files)
4. Review README.md troubleshooting section

## ✅ Setup Complete!

You should now have:
- ✓ Working Python environment
- ✓ All dependencies installed
- ✓ API key configured
- ✓ Sample data processed
- ✓ Output corpus generated

Ready to build your CPT corpus! 🎉
