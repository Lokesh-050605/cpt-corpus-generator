# orchestrator.py
"""
CPT Data Collector — Main Orchestrator
=======================================
Pipeline (LangGraph state-machine):

  ┌─────────────────┐
  │  parse_documents│  Stage 1 — DocumentParser  (PDF/DOCX/TXT/MD/HTML + OCR)
  └────────┬────────┘
           │
  ┌────────▼────────┐
  │ analyze_markdown│  Stage 2 — MarkdownAnalyzer
  │                 │   a) clean markdown (regex)
  │                 │   b) extract knowledge (regex)
  │                 │   c) LLM → corpus-building PLAN
  └────────┬────────┘
           │
     ┌─────┴──────┐
     │            │
  ┌──▼──┐     ┌───▼──┐
  │ LLM │     │ Web  │  Stage 3-A / 3-B  (run in sequence; could be parallel)
  │ gen │     │search│
  └──┬──┘     └───┬──┘
     │             │
     └──────┬──────┘
            │
  ┌─────────▼───────┐
  │ quality_control │  Stage 4 — DataQualityAgent
  └────────┬────────┘
           │
  ┌────────▼────────┐
  │    finalize     │  Stage 5 — save JSONL / TXT / metadata
  └─────────────────┘

If no documents are present in data/input/ the pipeline skips Stage 1 and
builds the corpus entirely from the LLM plan + web search.
"""

import json
import sys
from pathlib import Path
from typing import TypedDict, List, Dict, Optional, Annotated
import operator

from langgraph.graph import StateGraph, END

from src.agents.document_parser     import DocumentParser
from src.agents.markdown_analyzer   import MarkdownAnalyzer
from src.agents.llm_generation_agent import LLMGenerationAgent
from src.agents.web_search_agent    import WebSearchAgent
from src.agents.data_quality_agent  import DataQualityAgent
from src.config                     import OUTPUT_DIR, MAX_TERMS_TO_SEARCH, INPUT_DIR
from src.utils                      import setup_logger, save_json, print_banner

logger = setup_logger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# State schema
# ─────────────────────────────────────────────────────────────────────────────

class PipelineState(TypedDict):
    # Input
    slm_requirements:   str

    # Stage 1 — parsed documents
    parsed_docs:        List[Dict]
    has_documents:      bool           # True iff at least one doc was parsed

    # Stage 2 — analysis
    cleaned_docs:       List[Dict]
    knowledge:          Dict           # regex extractions
    plan:               Dict           # LLM corpus-building plan

    # Stage 3-A — LLM generated chunks
    llm_chunks:         List[str]

    # Stage 3-B — web search chunks
    web_chunks:         List[str]

    # Stage 4 — quality control
    raw_corpus:         List[str]
    cleaned_corpus:     List[str]
    quality_analysis:   Dict

    # Stage 5 — metadata
    corpus_metadata:    Dict


# ─────────────────────────────────────────────────────────────────────────────
# Orchestrator
# ─────────────────────────────────────────────────────────────────────────────

class CPTDataCollector:
    """
    Main orchestrator.

    Usage
    -----
    collector = CPTDataCollector()
    state     = collector.run("Build a corpus for a telecom domain SLM")
    """

    def __init__(self):
        self.doc_parser  = DocumentParser()
        self.md_analyzer = MarkdownAnalyzer()
        self.llm_agent   = LLMGenerationAgent()
        self.web_agent   = WebSearchAgent()
        self.qa_agent    = DataQualityAgent()

        self.workflow = self._build_workflow()
        self.app      = self.workflow.compile()
        logger.info("CPTDataCollector orchestrator ready")

    # ── Graph construction ────────────────────────────────────────────────────

    def _build_workflow(self) -> StateGraph:
        wf = StateGraph(PipelineState)

        wf.add_node("parse_documents",  self._node_parse_documents)
        wf.add_node("analyze_markdown", self._node_analyze_markdown)
        wf.add_node("llm_generate",     self._node_llm_generate)
        wf.add_node("web_search",       self._node_web_search)
        wf.add_node("quality_control",  self._node_quality_control)
        wf.add_node("finalize",         self._node_finalize)

        wf.set_entry_point("parse_documents")
        wf.add_edge("parse_documents",  "analyze_markdown")
        wf.add_edge("analyze_markdown", "llm_generate")
        wf.add_edge("llm_generate",     "web_search")
        wf.add_edge("web_search",       "quality_control")
        wf.add_edge("quality_control",  "finalize")
        wf.add_edge("finalize",         END)

        return wf

    # ── Node implementations ──────────────────────────────────────────────────

    def _node_parse_documents(self, state: PipelineState) -> PipelineState:
        print_banner("STAGE 1 — Document Parsing")

        docs = self.doc_parser.parse_all_documents(INPUT_DIR)

        # Save individual markdown files for inspection
        if docs:
            md_out = OUTPUT_DIR / "parsed_markdown"
            md_out.mkdir(parents=True, exist_ok=True)
            for doc in docs:
                self.doc_parser.save_markdown(doc, md_out)

        has_docs = bool(docs)
        if not has_docs:
            logger.info(
                "No documents found in data/input — pipeline will build corpus "
                "from LLM + web only."
            )

        state["parsed_docs"]   = docs
        state["has_documents"] = has_docs
        return state

    def _node_analyze_markdown(self, state: PipelineState) -> PipelineState:
        print_banner("STAGE 2 — Markdown Analysis & Planning")

        result = self.md_analyzer.analyze(
            parsed_docs      = state["parsed_docs"],
            slm_requirements = state["slm_requirements"],
        )

        state["cleaned_docs"] = result["cleaned_docs"]
        state["knowledge"]    = result["knowledge"]
        state["plan"]         = result["plan"]

        # Persist plan for inspection
        save_json(result["plan"],      OUTPUT_DIR / "corpus_plan.json")
        save_json(result["knowledge"], OUTPUT_DIR / "extracted_knowledge.json")

        logger.info(
            f"Plan ready | "
            f"topics={len(result['plan'].get('topics_to_generate',[]))} "
            f"queries={len(result['plan'].get('web_search_queries',[]))}"
        )
        return state

    def _node_llm_generate(self, state: PipelineState) -> PipelineState:
        print_banner("STAGE 3-A — LLM Content Generation")

        chunks = self.llm_agent.generate_all(
            plan         = state["plan"],
            knowledge    = state["knowledge"],
            cleaned_docs = state["cleaned_docs"],
        )

        state["llm_chunks"] = chunks
        logger.info(f"LLM produced {len(chunks)} text chunks")
        return state

    def _node_web_search(self, state: PipelineState) -> PipelineState:
        print_banner("STAGE 3-B — Web Search & Extraction")

        chunks = self.web_agent.run_from_plan(
            plan      = state["plan"],
            knowledge = state["knowledge"],
            extract_top_n = 3,
        )

        state["web_chunks"] = chunks
        logger.info(f"Web agent produced {len(chunks)} text chunks")
        return state

    def _node_quality_control(self, state: PipelineState) -> PipelineState:
        print_banner("STAGE 4 — Quality Control")

        raw_corpus = state["llm_chunks"] + state["web_chunks"]
        state["raw_corpus"] = raw_corpus
        logger.info(f"Raw corpus size: {len(raw_corpus)} chunks")

        cleaned     = self.qa_agent.clean_corpus(raw_corpus)
        analysis    = self.qa_agent.analyze_corpus_quality(cleaned)

        state["cleaned_corpus"]   = cleaned
        state["quality_analysis"] = analysis
        return state

    def _node_finalize(self, state: PipelineState) -> PipelineState:
        print_banner("STAGE 5 — Finalising & Saving")

        meta = {
            "slm_requirements":      state["slm_requirements"],
            "has_source_documents":  state["has_documents"],
            "source_documents":      len(state["parsed_docs"]),
            "llm_chunks_generated":  len(state["llm_chunks"]),
            "web_chunks_collected":  len(state["web_chunks"]),
            "raw_corpus_size":       len(state["raw_corpus"]),
            "final_corpus_size":     len(state["cleaned_corpus"]),
            "quality_metrics":       state["quality_analysis"],
            "plan_summary": {
                "domain":   state["plan"].get("domain_summary", ""),
                "topics":   len(state["plan"].get("topics_to_generate", [])),
                "queries":  len(state["plan"].get("web_search_queries", [])),
                "terms":    len(state["plan"].get("terms_to_define", [])),
            },
        }
        state["corpus_metadata"] = meta

        self._save_results(state)
        return state

    # ── Persistence ───────────────────────────────────────────────────────────

    def _save_results(self, state: PipelineState):
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        # JSONL — standard SLM fine-tuning format
        jsonl_path = OUTPUT_DIR / "training_corpus.jsonl"
        with open(jsonl_path, "w", encoding="utf-8") as f:
            for i, text in enumerate(state["cleaned_corpus"]):
                json.dump({"id": i, "text": text}, f, ensure_ascii=False)
                f.write("\n")

        # Plain text
        txt_path = OUTPUT_DIR / "training_corpus.txt"
        txt_path.write_text(
            "\n\n---\n\n".join(state["cleaned_corpus"]),
            encoding="utf-8",
        )

        # Metadata & artefacts
        save_json(state["corpus_metadata"], OUTPUT_DIR / "corpus_metadata.json")
        save_json(state["plan"],            OUTPUT_DIR / "corpus_plan.json")
        save_json(state["knowledge"],       OUTPUT_DIR / "extracted_knowledge.json")

        logger.info(f"All outputs saved to: {OUTPUT_DIR}")
        logger.info(f"  training_corpus.jsonl — {len(state['cleaned_corpus'])} entries")
        logger.info(f"  training_corpus.txt")
        logger.info(f"  corpus_metadata.json")
        logger.info(f"  corpus_plan.json")
        logger.info(f"  extracted_knowledge.json")
        if state["has_documents"]:
            logger.info(f"  parsed_markdown/   — individual .md files")

    # ── Public entry point ────────────────────────────────────────────────────

    def run(self, slm_requirements: str = "") -> Dict:
        """
        Execute the full pipeline.

        Parameters
        ----------
        slm_requirements : str
            Natural-language description of what the SLM should know / do.
            If empty, a generic domain is assumed.

        Returns
        -------
        final_state : Dict  (PipelineState)
        """
        print_banner("CPT DATA COLLECTOR — Pipeline Start")

        initial_state: PipelineState = {
            "slm_requirements": slm_requirements or "General-purpose technical assistant",
            "parsed_docs":      [],
            "has_documents":    False,
            "cleaned_docs":     [],
            "knowledge":        {},
            "plan":             {},
            "llm_chunks":       [],
            "web_chunks":       [],
            "raw_corpus":       [],
            "cleaned_corpus":   [],
            "quality_analysis": {},
            "corpus_metadata":  {},
        }

        final_state = self.app.invoke(initial_state)

        # ── Summary ──────────────────────────────────────────────────────────
        print_banner("Pipeline Complete ✓")
        meta = final_state["corpus_metadata"]
        qa   = final_state["quality_analysis"]

        print(f"  Source documents  : {meta['source_documents']}")
        print(f"  Has docs          : {meta['has_source_documents']}")
        print(f"  LLM chunks        : {meta['llm_chunks_generated']}")
        print(f"  Web chunks        : {meta['web_chunks_collected']}")
        print(f"  Raw corpus        : {meta['raw_corpus_size']}")
        print(f"  Final corpus      : {meta['final_corpus_size']} texts")
        print(f"  Total words       : {qa.get('total_words', 0):,}")
        print(f"  Avg quality score : {qa.get('avg_quality_score', 0):.2f}")

        return final_state


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    slm_req = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else ""
    collector = CPTDataCollector()
    collector.run(slm_requirements=slm_req)
