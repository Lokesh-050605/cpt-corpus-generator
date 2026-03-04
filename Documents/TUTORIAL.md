# CPT Data Collector - Complete Tutorial

## 🎓 Tutorial: From Zero to CPT Corpus

This tutorial walks you through creating a high-quality CPT corpus for a medical domain SLM.

### Scenario
You want to build a small language model (1-3B parameters) specialized in medical terminology and clinical documentation.

---

## Part 1: Setup (15 minutes)

### Step 1: Get the Code
```bash
# If you have the code in /home/claude/cpt_data_collector
cd /home/claude/cpt_data_collector
```

### Step 2: Run Setup
```bash
chmod +x setup.sh
./setup.sh
```

**Expected output:**
```
================================================
CPT Data Collector - Setup Script
================================================

Checking Python version...
✓ Python version OK: 3.10.12

Creating virtual environment...
✓ Virtual environment created

Installing Python packages...
✓ All packages installed successfully

✓ Setup Complete!
================================================
```

### Step 3: Get API Key
1. Open: https://makersuite.google.com/app/apikey
2. Sign in with Google
3. Click "Create API Key"
4. Copy the key (starts with `AIzaSy...`)

### Step 4: Configure
```bash
nano .env
```

Add:
```
GOOGLE_API_KEY=AIzaSyYour_Actual_Key_Here
MAX_WEB_RESULTS=5
MAX_TERMS_TO_SEARCH=30
QUALITY_THRESHOLD=0.6
```

Save (Ctrl+O, Enter, Ctrl+X)

---

## Part 2: Prepare Documents (10 minutes)

### Step 5: Gather Medical Documents

For this tutorial, let's create some sample medical content:

```bash
# Create a medical terminology document
cat > data/input/medical_terms.md << 'EOF'
# Medical Terminology Guide

## Common Medical Abbreviations

BP (Blood Pressure): The pressure exerted by circulating blood on vessel walls.
HR (Heart Rate): Number of heartbeats per minute.
CBC (Complete Blood Count): A blood test measuring various components.
MRI (Magnetic Resonance Imaging): Imaging technique using magnetic fields.
CT (Computed Tomography): X-ray imaging technique for detailed scans.

## Clinical Procedures

### Vital Signs Assessment
Monitoring vital signs includes measuring temperature, pulse, respiration, and blood pressure. These measurements provide crucial information about patient status.

### Patient History
A comprehensive patient history includes:
- Chief Complaint (CC): Primary reason for visit
- History of Present Illness (HPI): Detailed description
- Past Medical History (PMH): Previous conditions
- Medications currently being taken
- Allergies to medications or substances

### Physical Examination
Systematic examination of body systems:
1. General Appearance
2. Cardiovascular System
3. Respiratory System
4. Gastrointestinal System
5. Neurological Assessment

## Common Diagnoses

### Hypertension
Also known as High Blood Pressure (HBP). Condition where blood pressure remains elevated. Treatment includes lifestyle modifications and antihypertensive medications.

### Diabetes Mellitus (DM)
Metabolic disorder characterized by elevated blood glucose. Types include Type 1, Type 2, and Gestational Diabetes (GD).

### Chronic Obstructive Pulmonary Disease (COPD)
Progressive lung disease causing breathing difficulties. Commonly associated with smoking.

## Medical Documentation

SOAP Notes format:
- Subjective: Patient's description
- Objective: Observable findings
- Assessment: Clinical impression
- Plan: Treatment strategy

References:
- https://www.ncbi.nlm.nih.gov/
- https://www.mayoclinic.org/
EOF

# Create a clinical documentation guide
cat > data/input/clinical_doc.txt << 'EOF'
Clinical Documentation Standards

Proper clinical documentation is essential for patient care, legal protection, and reimbursement. Documentation should be clear, concise, accurate, and timely.

Key Principles:
1. Document all patient encounters
2. Use standardized terminology
3. Include date, time, and signature
4. Avoid abbreviations that could be misunderstood
5. Document patient education provided

Common Medical Errors to Avoid:
- Illegible handwriting
- Undocumented verbal orders
- Delayed documentation
- Incomplete patient information
- Missing consent forms

Electronic Health Records (EHR) have improved documentation quality by providing structured templates, decision support, and accessibility.

Laboratory Values:
Normal ranges for common tests:
- White Blood Cell Count (WBC): 4,500-11,000 cells/mcL
- Hemoglobin (Hgb): 13.5-17.5 g/dL (male), 12.0-15.5 g/dL (female)
- Platelet Count: 150,000-400,000/mcL
- Blood Glucose: 70-100 mg/dL (fasting)

Medication Administration:
Follow the "Five Rights":
1. Right Patient
2. Right Medication
3. Right Dose
4. Right Route
5. Right Time
EOF

echo "✓ Sample medical documents created"
```

### Step 6: Verify Documents
```bash
ls -lh data/input/
```

You should see:
- medical_terms.md
- clinical_doc.txt
- sample_ml_document.md (from setup)

---

## Part 3: Run Collection (20 minutes)

### Step 7: Activate Environment
```bash
source venv/bin/activate
```

You should see `(venv)` in your prompt.

### Step 8: Start Collection
```bash
python main.py "Build a comprehensive medical SLM for clinical documentation, focusing on medical terminology, procedures, and standard documentation practices"
```

**What happens:**

```
================================================
  CPT DATA COLLECTOR
================================================
Building high-quality training corpus for Small Language Models

SLM Requirements:
  Build a comprehensive medical SLM for clinical documentation...

Found 3 input documents

================================================
  STEP 1: Parsing Documents
================================================
INFO - DocumentParser initialized. Supported formats: ['.pdf', '.docx', '.txt', '.md', '.html']
INFO - Parsing Markdown: medical_terms.md
INFO - Parsing TXT: clinical_doc.txt
INFO - Parsing Markdown: sample_ml_document.md
INFO - Successfully parsed 3 documents

================================================
  STEP 2: Extracting Knowledge
================================================
INFO - Extracting abbreviations from documents...
INFO - Found 18 unique abbreviations
INFO - Extracting key terms from documents...
INFO - Extracted 45 key terms

================================================
  STEP 3: Expanding Abbreviations
================================================
INFO - Expanding 18 abbreviations...
[Gemini API calls - ~2 minutes]

================================================
  STEP 4: Expanding Key Terms
================================================
INFO - Expanding 30 terms...
[Gemini API calls - ~3 minutes]

================================================
  STEP 5: Web Research
================================================
INFO - Searching for 30 terms...
[Web searches and extraction - ~5 minutes]

================================================
  STEP 6: Extracting Document URLs
================================================
INFO - Extracting from 2 document URLs...

================================================
  STEP 7: Assembling Corpus
================================================
INFO - Assembled raw corpus: 87 texts

================================================
  STEP 8: Quality Control
================================================
INFO - Cleaning corpus...
INFO - Removed 12 exact duplicates
INFO - Removed 8 near duplicates
INFO - Quality control complete: 67 texts

================================================
  STEP 9: Finalizing Corpus
================================================
INFO - Results saved to data/output/
INFO - training_corpus.jsonl (67 texts)

================================================
  SUCCESS! Corpus Generation Complete
================================================
```

### Step 9: Review Results
```bash
# Check what was created
ls -lh data/output/

# View metadata
cat data/output/corpus_metadata.json

# Preview corpus
head -n 50 data/output/training_corpus.txt
```

---

## Part 4: Quality Analysis (10 minutes)

### Step 10: Analyze the Corpus
```python
# Create analysis script
cat > analyze_corpus.py << 'EOF'
import json
from pathlib import Path

# Load metadata
with open('data/output/corpus_metadata.json') as f:
    meta = json.load(f)

print("\n" + "="*60)
print("CORPUS ANALYSIS")
print("="*60)

print(f"\n📊 Size Metrics:")
print(f"  Source documents: {meta['source_documents']}")
print(f"  Final corpus size: {meta['final_corpus_size']} texts")
print(f"  Total words: {meta['quality_metrics']['total_words']:,}")
print(f"  Avg text length: {meta['quality_metrics']['avg_text_length']:.0f} words")

print(f"\n📈 Quality Metrics:")
print(f"  Avg quality score: {meta['quality_metrics']['avg_quality_score']:.2f}")
print(f"  High quality texts: {meta['quality_metrics']['high_quality_count']}")
print(f"  Medium quality: {meta['quality_metrics']['medium_quality_count']}")
print(f"  Low quality: {meta['quality_metrics']['low_quality_count']}")

print(f"\n🔍 Knowledge Extracted:")
print(f"  Abbreviations: {meta['abbreviations_expanded']}")
print(f"  Terms defined: {meta['terms_expanded']}")
print(f"  Web articles: {meta['web_articles']}")
print(f"  Document URLs: {meta['document_urls']}")

print(f"\n📉 Data Reduction:")
raw = meta['raw_corpus_size']
final = meta['final_corpus_size']
reduction = ((raw - final) / raw * 100) if raw > 0 else 0
print(f"  Raw corpus: {raw} texts")
print(f"  After dedup/quality: {final} texts")
print(f"  Reduction: {reduction:.1f}%")

# Load knowledge base
with open('data/output/knowledge_base.json') as f:
    kb = json.load(f)

print(f"\n📚 Domain Knowledge:")
print(f"  Abbreviations found: {len(kb['abbreviations'])}")
print(f"  Key terms: {len(kb['key_terms'])}")
print(f"  URLs extracted: {len(kb['urls'])}")

print(f"\nTop 10 terms:")
for term in kb['key_terms'][:10]:
    print(f"  - {term}")

print("\n" + "="*60)
EOF

python analyze_corpus.py
```

**Expected output:**
```
============================================================
CORPUS ANALYSIS
============================================================

📊 Size Metrics:
  Source documents: 3
  Final corpus size: 67 texts
  Total words: 18,234
  Avg text length: 272 words

📈 Quality Metrics:
  Avg quality score: 0.73
  High quality texts: 42
  Medium quality: 19
  Low quality: 6

🔍 Knowledge Extracted:
  Abbreviations: 18
  Terms defined: 30
  Web articles: 28
  Document URLs: 2

📉 Data Reduction:
  Raw corpus: 87 texts
  After dedup/quality: 67 texts
  Reduction: 23.0%

📚 Domain Knowledge:
  Abbreviations found: 18
  Key terms: 45
  URLs extracted: 2

Top 10 terms:
  - hypertension
  - diabetes
  - clinical
  - documentation
  - patient
  - blood
  - medical
  - assessment
  - treatment
  - diagnosis
============================================================
```

### Step 11: Inspect Specific Content
```bash
# View expanded abbreviations
cat data/output/expanded_abbreviations.json | jq '.[:3]'

# View expanded terms
cat data/output/expanded_terms.json | jq '.[:3]'

# Sample from corpus
head -n 10 data/output/training_corpus.jsonl
```

---

## Part 5: Use the Corpus (5 minutes)

### Step 12: Prepare for Training

Your corpus is ready in two formats:

**JSONL (Recommended):**
```bash
cat data/output/training_corpus.jsonl
```
Each line is a JSON object:
```json
{"id": 0, "text": "BP (Blood Pressure): Blood Pressure..."}
{"id": 1, "text": "Heart Rate (HR): Number of heartbeats..."}
```

**Plain Text:**
```bash
cat data/output/training_corpus.txt
```
Texts separated by `---`

### Step 13: Example Training Integration
```python
# Example with Hugging Face
from datasets import load_dataset

# Load your corpus
dataset = load_dataset(
    'json',
    data_files='data/output/training_corpus.jsonl'
)

print(f"Dataset size: {len(dataset['train'])}")
print(f"First example: {dataset['train'][0]['text'][:100]}")

# Now use with your training pipeline
# trainer.train(dataset)
```

---

## Part 6: Iteration (Optional)

### Step 14: Add More Documents

To improve your corpus:

```bash
# Add more medical documents
cp /path/to/more/medical/docs/* data/input/

# Run again with merged output
python main.py "Enhanced medical domain coverage"

# The new run will process all documents
```

### Step 15: Merge Multiple Runs
```bash
# If you have multiple runs in different folders
cat data/output/run1/training_corpus.jsonl \
    data/output/run2/training_corpus.jsonl \
    > final_corpus.jsonl

# Deduplicate if needed
python << 'EOF'
import json
seen = set()
with open('final_corpus.jsonl') as f_in, \
     open('deduped_corpus.jsonl', 'w') as f_out:
    for line in f_in:
        data = json.loads(line)
        text_hash = hash(data['text'])
        if text_hash not in seen:
            seen.add(text_hash)
            json.dump(data, f_out)
            f_out.write('\n')
print(f"Unique texts: {len(seen)}")
EOF
```

---

## 🎯 Success Checklist

After completing this tutorial, you should have:

- [x] Installed and configured the system
- [x] Created/gathered domain documents
- [x] Run the full collection pipeline
- [x] Generated a high-quality corpus
- [x] Analyzed quality metrics
- [x] Corpus ready for training

## 📊 Expected Results

For 3 medical documents, you should get:
- **Corpus size**: 50-100 texts
- **Total words**: 10,000-30,000
- **Quality score**: 0.6-0.8
- **Processing time**: 15-25 minutes

## 🚀 Next Steps

1. **Add more documents**: Aim for 20-50 domain documents
2. **Run multiple times**: Different document sets
3. **Merge corpora**: Combine outputs
4. **Train your SLM**: Use the corpus for CPT
5. **Evaluate**: Test SLM on domain tasks

## 💡 Pro Tips

**For better results:**
- Use authoritative sources (textbooks, medical journals)
- Include variety (terminology, procedures, documentation)
- Check quality metrics after each run
- Iterate with different document combinations
- Combine with existing medical datasets

**Common improvements:**
- Increase MAX_TERMS_TO_SEARCH for more coverage
- Add domain-specific post-processing
- Filter by medical relevance
- Enhance abbreviation detection

## 🎓 You Did It!

Congratulations! You've successfully:
1. Set up an intelligent data collection system
2. Processed real medical documents
3. Generated a CPT-ready corpus
4. Learned the complete workflow

Your medical domain SLM is one step closer to reality! 🏥🤖

---

**Questions?** Check:
- README.md for overview
- SETUP_GUIDE.md for detailed setup
- QUICK_REFERENCE.md for commands
- ARCHITECTURE.md for technical details
