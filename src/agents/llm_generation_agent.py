# llm_generation_agent.py
"""
Stage 3-A — LLM Generation Agent
Executes the corpus-building plan produced by MarkdownAnalyzer.
Generates: topic articles, term definitions, abbreviation expansions,
Q&A pairs, and a domain overview.

All outputs are plain text strings ready to be assembled into the corpus.
"""

import re
import time
import json
from typing import List, Dict, Optional

import google.generativeai as genai
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.prompts import PromptTemplate

from src.config import GOOGLE_API_KEY, GEMINI_MODEL, TEMPERATURE, MAX_TOKENS
from src.utils import setup_logger

logger = setup_logger(__name__)
genai.configure(api_key=GOOGLE_API_KEY)

# ── Rate-limit helper ─────────────────────────────────────────────────────────

def _rate_limit(delay: float = 1.2):
    time.sleep(delay)


# ── Prompt templates ──────────────────────────────────────────────────────────

_TOPIC_PROMPT = PromptTemplate(
    template="""You are a technical writer creating training data for an SLM.

Domain context: {domain_summary}

Write a well-structured educational article on the topic below.
Include: definition, key concepts, practical examples, and common use-cases.
Target length: approximately {word_count} words.
Write in clear, plain English. Use markdown headings (##) to structure sections.

Topic: {topic}
Subtopics to cover: {subtopics}

Special instructions: {instructions}

Begin the article now:
""",
    input_variables=["domain_summary", "word_count", "topic", "subtopics", "instructions"],
)

_ABBR_PROMPT = PromptTemplate(
    template="""You are a domain expert creating a glossary entry.

Domain: {domain_summary}
Abbreviation: {abbr}
Known expansion (may be empty): {expansion}

Write a concise glossary entry with:
- Full form
- One-sentence definition
- Domain it belongs to
- A short example sentence

Format:
**{abbr}** (*<full form>*): <definition>
*Domain*: <domain>
*Example*: <example sentence>
""",
    input_variables=["domain_summary", "abbr", "expansion"],
)

_TERM_PROMPT = PromptTemplate(
    template="""You are a technical writer creating a glossary for an SLM training corpus.

Domain: {domain_summary}
Term: {term}

Write a thorough glossary entry:
- Definition (2-3 sentences)
- Key characteristics (bullet list)
- Practical example or use-case
- Related terms (comma-separated)

Keep the total under 200 words.
""",
    input_variables=["domain_summary", "term"],
)

_QA_PROMPT = PromptTemplate(
    template="""You are creating question-answer pairs for SLM fine-tuning.

Domain: {domain_summary}
Question: {question}
Answer hint: {answer_hint}

Write a thorough, accurate answer (100-200 words). Use plain prose, no bullet spam.
""",
    input_variables=["domain_summary", "question", "answer_hint"],
)

_DOMAIN_OVERVIEW_PROMPT = PromptTemplate(
    template="""You are creating training data for an SLM specialised in the following domain.

Domain description: {domain_summary}
Corpus goals: {corpus_goals}

Write a comprehensive domain overview (600-900 words) that covers:
1. What the domain is and why it matters
2. Core principles and concepts
3. Major sub-fields or specialisations
4. Typical tools, technologies, or methodologies
5. Career paths or application areas

Write in clear, authoritative prose with markdown headings.
""",
    input_variables=["domain_summary", "corpus_goals"],
)


# ─────────────────────────────────────────────────────────────────────────────
# LLMGenerationAgent
# ─────────────────────────────────────────────────────────────────────────────

class LLMGenerationAgent:
    """
    Generates corpus texts using Gemini based on the plan from MarkdownAnalyzer.

    Public methods
    --------------
    generate_all(plan, knowledge, cleaned_docs) → List[str]
        Run the full generation pipeline and return a list of raw text chunks.
    """

    def __init__(self, request_delay: float = 1.2):
        self.llm = ChatGoogleGenerativeAI(
            model=GEMINI_MODEL,
            temperature=TEMPERATURE,
            max_output_tokens=MAX_TOKENS,
            google_api_key=GOOGLE_API_KEY,
        )
        self.delay = request_delay
        logger.info(f"LLMGenerationAgent ready (delay={request_delay}s)")

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _call(self, prompt_template: PromptTemplate, variables: Dict) -> str:
        """Invoke the LLM and return content string."""
        try:
            chain = prompt_template | self.llm
            resp  = chain.invoke(variables)
            return resp.content.strip()
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            return ""

    # ── Domain overview ───────────────────────────────────────────────────────

    def generate_domain_overview(self, plan: Dict) -> str:
        logger.info("Generating domain overview…")
        text = self._call(_DOMAIN_OVERVIEW_PROMPT, {
            "domain_summary": plan.get("domain_summary", ""),
            "corpus_goals":   "\n".join(f"- {g}" for g in plan.get("corpus_goals", [])),
        })
        _rate_limit(self.delay)
        return text

    # ── Topic articles ────────────────────────────────────────────────────────

    def generate_topic_article(self, topic_spec: Dict, domain_summary: str) -> str:
        subtopics = ", ".join(topic_spec.get("subtopics", []))
        text = self._call(_TOPIC_PROMPT, {
            "domain_summary": domain_summary,
            "word_count":     topic_spec.get("target_word_count", 400),
            "topic":          topic_spec.get("topic", ""),
            "subtopics":      subtopics or "all relevant subtopics",
            "instructions":   topic_spec.get("llm_instructions", ""),
        })
        _rate_limit(self.delay)
        return text

    def generate_all_topics(self, plan: Dict) -> List[str]:
        topics   = plan.get("topics_to_generate", [])
        domain   = plan.get("domain_summary", "")
        results  = []
        logger.info(f"Generating {len(topics)} topic articles…")
        for i, spec in enumerate(topics):
            logger.info(f"  Topic {i+1}/{len(topics)}: {spec.get('topic','')}")
            text = self.generate_topic_article(spec, domain)
            if text:
                results.append(text)
        logger.info(f"Generated {len(results)} topic articles")
        return results

    # ── Abbreviation expansions ───────────────────────────────────────────────

    def expand_abbreviation(
        self,
        abbr: str,
        expansion: str,
        domain_summary: str,
    ) -> str:
        return self._call(_ABBR_PROMPT, {
            "domain_summary": domain_summary,
            "abbr":           abbr,
            "expansion":      expansion,
        })

    def expand_all_abbreviations(
        self,
        plan: Dict,
        knowledge: Dict,
    ) -> List[str]:
        abbr_list = plan.get("abbreviations_to_expand", [])
        known     = knowledge.get("abbreviations", {})
        domain    = plan.get("domain_summary", "")
        results   = []
        logger.info(f"Expanding {len(abbr_list)} abbreviations…")
        for i, abbr in enumerate(abbr_list):
            expansion = known.get(abbr, "")
            logger.info(f"  Abbr {i+1}/{len(abbr_list)}: {abbr}")
            text = self.expand_abbreviation(abbr, expansion, domain)
            if text:
                results.append(text)
            _rate_limit(self.delay)
        logger.info(f"Generated {len(results)} abbreviation entries")
        return results

    # ── Term definitions ──────────────────────────────────────────────────────

    def define_term(self, term: str, domain_summary: str) -> str:
        return self._call(_TERM_PROMPT, {
            "domain_summary": domain_summary,
            "term":           term,
        })

    def define_all_terms(self, plan: Dict) -> List[str]:
        terms  = plan.get("terms_to_define", [])
        domain = plan.get("domain_summary", "")
        results = []
        logger.info(f"Defining {len(terms)} terms…")
        for i, term in enumerate(terms):
            logger.info(f"  Term {i+1}/{len(terms)}: {term}")
            text = self.define_term(term, domain)
            if text:
                results.append(text)
            _rate_limit(self.delay)
        logger.info(f"Generated {len(results)} term definitions")
        return results

    # ── Q&A pairs ─────────────────────────────────────────────────────────────

    def generate_qa_pair(self, qa_spec: Dict, domain_summary: str) -> str:
        question = qa_spec.get("question", "")
        hint     = qa_spec.get("answer_hint", "")
        answer   = self._call(_QA_PROMPT, {
            "domain_summary": domain_summary,
            "question":       question,
            "answer_hint":    hint,
        })
        if answer:
            return f"Q: {question}\n\nA: {answer}"
        return ""

    def generate_all_qa_pairs(self, plan: Dict) -> List[str]:
        qa_list = plan.get("qa_pairs_to_generate", [])
        domain  = plan.get("domain_summary", "")
        results = []
        logger.info(f"Generating {len(qa_list)} Q&A pairs…")
        for i, spec in enumerate(qa_list):
            logger.info(f"  QA {i+1}/{len(qa_list)}: {spec.get('question','')[:60]}")
            text = self.generate_qa_pair(spec, domain)
            if text:
                results.append(text)
            _rate_limit(self.delay)
        logger.info(f"Generated {len(results)} Q&A pairs")
        return results

    # ── Original document texts ───────────────────────────────────────────────

    @staticmethod
    def collect_document_texts(cleaned_docs: List[Dict]) -> List[str]:
        """Return the cleaned markdown text from source documents."""
        texts = []
        for doc in cleaned_docs:
            md = doc.get("markdown", "").strip()
            if md:
                texts.append(md)
        logger.info(f"Collected {len(texts)} source document texts")
        return texts

    # ── Full pipeline ─────────────────────────────────────────────────────────

    def generate_all(
        self,
        plan: Dict,
        knowledge: Dict,
        cleaned_docs: List[Dict],
    ) -> List[str]:
        """
        Run the full LLM generation pipeline.
        Returns a flat list of text chunks ready for the corpus assembler.
        """
        corpus_chunks: List[str] = []

        # 0 — original documents
        corpus_chunks.extend(self.collect_document_texts(cleaned_docs))

        # 1 — domain overview
        overview = self.generate_domain_overview(plan)
        if overview:
            corpus_chunks.append(overview)

        # 2 — topic articles
        corpus_chunks.extend(self.generate_all_topics(plan))

        # 3 — abbreviation glossary
        corpus_chunks.extend(self.expand_all_abbreviations(plan, knowledge))

        # 4 — term definitions
        corpus_chunks.extend(self.define_all_terms(plan))

        # 5 — Q&A pairs
        corpus_chunks.extend(self.generate_all_qa_pairs(plan))

        logger.info(f"LLM generation complete | {len(corpus_chunks)} total chunks")
        return corpus_chunks
