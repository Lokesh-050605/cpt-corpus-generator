# markdown_analyzer.py
"""
Stage 2 — Markdown Analyzer
Takes the Markdown output from DocumentParser, cleans it, extracts structured
knowledge with regex, then calls the LLM once to produce a *corpus-building plan*
that downstream agents (LLMGenerationAgent, WebSearchAgent) execute.

If no documents are provided the planner still works — it produces a plan
purely from the SLM requirements string.
"""

import re
import json
from typing import List, Dict, Optional
from collections import Counter

import google.generativeai as genai
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.prompts import PromptTemplate

from src.config import GOOGLE_API_KEY, GEMINI_MODEL, TEMPERATURE, MAX_TOKENS
from src.utils import setup_logger, extract_abbreviations, extract_urls

logger = setup_logger(__name__)
genai.configure(api_key=GOOGLE_API_KEY)


# ─────────────────────────────────────────────────────────────────────────────
# MarkdownCleaner  (pure regex, no LLM)
# ─────────────────────────────────────────────────────────────────────────────

class MarkdownCleaner:
    """
    Strips noise from raw Markdown text produced by the DocumentParser.

    Operations
    ----------
    • Remove navigation / boilerplate footers / cookie notices
    • Collapse excessive blank lines (>2 → 2)
    • Remove repeated header/separator lines (e.g. "====", "----")
    • Strip inline HTML artifacts
    • Normalise whitespace inside paragraphs
    """

    _NOISE_PATTERNS = [
        r'©\s*\d{4}.*?rights\s+reserved',
        r'privacy\s+policy',
        r'terms\s+of\s+(service|use)',
        r'cookie\s+policy',
        r'skip\s+to\s+(main\s+)?content',
        r'sign\s+up\s*\|?\s*log\s*in',
        r'share\s+on\s+(facebook|twitter|linkedin)',
        r'subscribe\s+to\s+our\s+newsletter',
        r'all\s+rights\s+reserved',
        r'<[^>]+>',                          # residual HTML tags
        r'\[!\[.*?\]\(.*?\)\]',              # badge markdown images
    ]

    _COMPILED = [re.compile(p, re.IGNORECASE | re.DOTALL) for p in _NOISE_PATTERNS]

    @classmethod
    def clean(cls, md_text: str) -> str:
        text = md_text

        # Remove noise patterns
        for pattern in cls._COMPILED:
            text = pattern.sub("", text)

        # Remove pure separator lines  (===, ---, ___)
        text = re.sub(r'^[\-=_]{3,}\s*$', '', text, flags=re.MULTILINE)

        # Collapse 3+ consecutive blank lines → 2
        text = re.sub(r'\n{3,}', '\n\n', text)

        # Normalise whitespace inside lines (not leading spaces = code blocks)
        lines = []
        for line in text.splitlines():
            if not line.startswith('    ') and not line.startswith('\t'):
                line = re.sub(r'[ \t]{2,}', ' ', line)
            lines.append(line)
        text = "\n".join(lines)

        return text.strip()


# ─────────────────────────────────────────────────────────────────────────────
# KnowledgeExtractor  (pure regex, no LLM)
# ─────────────────────────────────────────────────────────────────────────────

class RegexKnowledgeExtractor:
    """
    Extracts structured knowledge from clean Markdown using regex patterns.

    Returns a dict with:
        abbreviations   : {ABBR: expansion}
        headings        : [str]            section / topic titles
        key_terms       : [str]            CamelCase, hyphenated, ACRONYMS
        entities        : [str]            multi-word proper nouns
        standards       : [str]            ISO/RFC/IEEE refs
        urls            : [str]
        code_snippets   : [str]            fenced code blocks
        top_words       : [str]            most frequent content words
    """

    _STOP_WORDS = {
        'the','a','an','is','are','was','were','be','been','being',
        'have','has','had','do','does','did','will','would','could',
        'should','may','might','must','shall','can','need','dare',
        'ought','used','to','of','in','for','on','with','at','by',
        'from','up','about','into','through','during','before',
        'after','above','below','between','each','more','also','and',
        'or','but','if','then','than','so','yet','both','nor','not',
        'this','that','these','those','it','its','we','our','they',
        'their','you','your','he','she','his','her','what','which',
        'who','whom','when','where','why','how','all','any','both',
        'each','few','many','much','other','some','such','no','only',
        'same','very','just','because','as','until','while','i',
    }

    # Patterns
    _ABBR_P1 = re.compile(r'([A-Z]{2,10})\s*\(([^)]{3,60})\)')
    _ABBR_P2 = re.compile(r'([A-Za-z][^(]{2,50})\s*\(([A-Z]{2,10})\)')
    _HEADING  = re.compile(r'^#{1,6}\s+(.+)$', re.MULTILINE)
    _CAMEL    = re.compile(r'\b[A-Z][a-z]+(?:[A-Z][a-z]+)+\b')
    _HYPHEN   = re.compile(r'\b[a-z]+(?:-[a-z]+)+\b')
    _ACRONYM  = re.compile(r'\b[A-Z]{2,}\b')
    _ENTITY   = re.compile(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b')
    _STANDARD = re.compile(r'\b(ISO|RFC|IEEE|ANSI|NIST|IEC)\s*[\d\-]+\b', re.IGNORECASE)
    _CODE_BLK = re.compile(r'```[\w]*\n(.*?)```', re.DOTALL)
    _URL      = re.compile(
        r'https?://(?:www\.)?[-a-zA-Z0-9@:%._+~#=]{1,256}'
        r'\.[a-zA-Z0-9()]{1,6}\b[-a-zA-Z0-9()@:%_+.~#?&/=]*'
    )

    def extract(self, md_text: str) -> Dict:
        # Abbreviations
        abbrevs = {}
        for m in self._ABBR_P1.finditer(md_text):
            abbr, exp = m.groups()
            if len(exp.split()) <= 8:
                abbrevs[abbr] = exp.strip()
        for m in self._ABBR_P2.finditer(md_text):
            exp, abbr = m.groups()
            if len(exp.split()) <= 8:
                abbrevs[abbr] = exp.strip()

        headings = self._HEADING.findall(md_text)

        # Strip code blocks before term extraction to avoid polluting terms
        text_no_code = self._CODE_BLK.sub("", md_text)

        key_terms = list(set(
            self._CAMEL.findall(text_no_code)
            + self._HYPHEN.findall(text_no_code)
            + [a for a in self._ACRONYM.findall(text_no_code) if len(a) >= 2]
        ))

        entities  = list(set(self._ENTITY.findall(text_no_code)))
        standards = list(set(self._STANDARD.findall(text_no_code)))
        urls      = list(set(self._URL.findall(md_text)))
        code_snippets = self._CODE_BLK.findall(md_text)

        # Top-N content words
        words = re.findall(r'\b[a-zA-Z]{4,}\b', text_no_code.lower())
        freq  = Counter(w for w in words if w not in self._STOP_WORDS)
        top_words = [w for w, _ in freq.most_common(50)]

        return {
            "abbreviations": abbrevs,
            "headings":      headings,
            "key_terms":     key_terms[:100],
            "entities":      entities[:60],
            "standards":     standards,
            "urls":          urls,
            "code_snippets": code_snippets[:20],
            "top_words":     top_words,
        }

    def extract_from_docs(self, docs: List[Dict]) -> Dict:
        """Merge extractions from multiple documents."""
        merged = {
            "abbreviations": {},
            "headings":      [],
            "key_terms":     [],
            "entities":      [],
            "standards":     [],
            "urls":          [],
            "code_snippets": [],
            "top_words":     [],
        }
        for doc in docs:
            md = doc.get("markdown", doc.get("text", ""))
            ex = self.extract(md)
            merged["abbreviations"].update(ex["abbreviations"])
            for key in ("headings", "key_terms", "entities", "standards",
                        "urls", "code_snippets", "top_words"):
                merged[key].extend(ex[key])

        # Deduplicate lists
        for key in ("headings", "key_terms", "entities", "standards",
                    "urls", "code_snippets", "top_words"):
            merged[key] = list(dict.fromkeys(merged[key]))  # preserves order

        return merged


# ─────────────────────────────────────────────────────────────────────────────
# CorpusPlannerLLM
# ─────────────────────────────────────────────────────────────────────────────

_PLAN_PROMPT = PromptTemplate(
    template="""You are a data-engineering architect.
Your task: design a detailed corpus-building plan for fine-tuning a Small Language
Model (SLM) with the given requirements and available domain knowledge.

=== SLM REQUIREMENTS ===
{slm_requirements}

=== EXTRACTED DOMAIN KNOWLEDGE ===
Headings / topics from documents:
{headings}

Key abbreviations (sample):
{abbreviations}

Key technical terms (sample):
{key_terms}

Entities:
{entities}

Standards mentioned:
{standards}

Top content words:
{top_words}

Has source documents: {has_docs}

=== YOUR TASK ===
Produce a JSON object (and ONLY the JSON — no markdown, no preamble) with this schema:

{{
  "domain_summary": "<2-3 sentence description of the domain>",
  "corpus_goals": ["<goal 1>", "<goal 2>", ...],
  "topics_to_generate": [
    {{
      "topic": "<topic name>",
      "subtopics": ["<sub1>", "<sub2>"],
      "llm_instructions": "<what the LLM should write>",
      "target_word_count": <int>
    }},
    ...
  ],
  "web_search_queries": ["<query 1>", "<query 2>", ...],
  "abbreviations_to_expand": ["<ABBR1>", "<ABBR2>", ...],
  "terms_to_define": ["<term1>", "<term2>", ...],
  "qa_pairs_to_generate": [
    {{"question": "<Q>", "answer_hint": "<hint>"}},
    ...
  ],
  "estimated_corpus_size_words": <int>
}}

Rules:
- topics_to_generate: at least 10 diverse topics covering the domain
- web_search_queries: at least 15 specific search queries
- abbreviations_to_expand: pick the 20 most important from the list above
- terms_to_define: at least 15 technical terms
- qa_pairs_to_generate: at least 20 Q&A pairs relevant to the domain
- If has_docs is false, infer everything from slm_requirements alone.
- Return ONLY valid JSON, nothing else.
""",
    input_variables=[
        "slm_requirements", "headings", "abbreviations",
        "key_terms", "entities", "standards", "top_words", "has_docs",
    ],
)


class CorpusPlannerLLM:
    """
    Calls the LLM once with the extracted knowledge and SLM requirements
    and returns a structured corpus-building plan.
    """

    def __init__(self):
        self.llm = ChatGoogleGenerativeAI(
            model=GEMINI_MODEL,
            temperature=0.4,
            max_output_tokens=MAX_TOKENS,
            google_api_key=GOOGLE_API_KEY,
        )
        logger.info("CorpusPlannerLLM ready")

    def _fmt(self, items, limit: int = 30) -> str:
        if isinstance(items, dict):
            sample = dict(list(items.items())[:limit])
            return json.dumps(sample, indent=2)
        return ", ".join(str(i) for i in list(items)[:limit])

    def create_plan(
        self,
        slm_requirements: str,
        knowledge: Dict,
        has_docs: bool,
    ) -> Dict:
        logger.info("Generating corpus-building plan via LLM…")

        chain = _PLAN_PROMPT | self.llm
        response = chain.invoke({
            "slm_requirements": slm_requirements or "General-purpose technical assistant",
            "headings":       self._fmt(knowledge.get("headings", []), 20),
            "abbreviations":  self._fmt(knowledge.get("abbreviations", {}), 20),
            "key_terms":      self._fmt(knowledge.get("key_terms", []), 25),
            "entities":       self._fmt(knowledge.get("entities", []), 20),
            "standards":      self._fmt(knowledge.get("standards", []), 10),
            "top_words":      self._fmt(knowledge.get("top_words", []), 30),
            "has_docs":       str(has_docs),
        })

        raw = response.content.strip()

        # Strip accidental markdown fences
        raw = re.sub(r'^```(?:json)?\n?', '', raw)
        raw = re.sub(r'\n?```$', '', raw)

        try:
            plan = json.loads(raw)
        except json.JSONDecodeError as e:
            logger.error(f"Plan JSON parse failed: {e}\nRaw:\n{raw[:500]}")
            # Return a minimal fallback plan
            plan = {
                "domain_summary": slm_requirements,
                "corpus_goals": ["Build domain corpus"],
                "topics_to_generate": [],
                "web_search_queries": [slm_requirements],
                "abbreviations_to_expand": list(knowledge.get("abbreviations", {}).keys())[:20],
                "terms_to_define": knowledge.get("key_terms", [])[:15],
                "qa_pairs_to_generate": [],
                "estimated_corpus_size_words": 50000,
            }

        logger.info(
            f"Plan created | topics={len(plan.get('topics_to_generate',[]))} "
            f"queries={len(plan.get('web_search_queries',[]))} "
            f"terms={len(plan.get('terms_to_define',[]))}"
        )
        return plan


# ─────────────────────────────────────────────────────────────────────────────
# MarkdownAnalyzer  (façade)
# ─────────────────────────────────────────────────────────────────────────────

class MarkdownAnalyzer:
    """
    Public interface for Stage 2.

    Usage
    -----
    analyzer = MarkdownAnalyzer()
    result   = analyzer.analyze(parsed_docs, slm_requirements)

    result keys:
        cleaned_docs   : List[Dict]  — docs with 'markdown' cleaned in-place
        knowledge      : Dict        — merged regex extractions
        plan           : Dict        — LLM corpus-building plan
    """

    def __init__(self):
        self.cleaner   = MarkdownCleaner()
        self.extractor = RegexKnowledgeExtractor()
        self.planner   = CorpusPlannerLLM()
        logger.info("MarkdownAnalyzer ready")

    def clean_docs(self, docs: List[Dict]) -> List[Dict]:
        """Clean markdown in every document (in-place copy)."""
        cleaned = []
        for doc in docs:
            d = dict(doc)
            d["markdown"] = self.cleaner.clean(doc.get("markdown", ""))
            cleaned.append(d)
            logger.debug(f"Cleaned {doc.get('filename','?')}")
        logger.info(f"Cleaned {len(cleaned)} documents")
        return cleaned

    def extract_knowledge(self, docs: List[Dict]) -> Dict:
        """Extract regex-based knowledge from all documents."""
        knowledge = self.extractor.extract_from_docs(docs)
        logger.info(
            f"Knowledge extracted | "
            f"abbrevs={len(knowledge['abbreviations'])} "
            f"terms={len(knowledge['key_terms'])} "
            f"headings={len(knowledge['headings'])}"
        )
        return knowledge

    def create_plan(
        self,
        slm_requirements: str,
        knowledge: Dict,
        has_docs: bool,
    ) -> Dict:
        """Ask the LLM to design the corpus-building plan."""
        return self.planner.create_plan(slm_requirements, knowledge, has_docs)

    def analyze(
        self,
        parsed_docs: List[Dict],
        slm_requirements: str = "",
    ) -> Dict:
        """
        Full Stage 2 pipeline:
        1. Clean markdown in each document.
        2. Extract knowledge with regex.
        3. Ask LLM to produce a corpus-building plan.
        """
        has_docs = bool(parsed_docs)

        # 1 — clean
        cleaned_docs = self.clean_docs(parsed_docs) if has_docs else []

        # 2 — extract
        knowledge = self.extract_knowledge(cleaned_docs) if has_docs else {
            "abbreviations": {},
            "headings":      [],
            "key_terms":     [],
            "entities":      [],
            "standards":     [],
            "urls":          [],
            "code_snippets": [],
            "top_words":     [],
        }

        # 3 — plan
        plan = self.create_plan(slm_requirements, knowledge, has_docs)

        return {
            "cleaned_docs": cleaned_docs,
            "knowledge":    knowledge,
            "plan":         plan,
        }
