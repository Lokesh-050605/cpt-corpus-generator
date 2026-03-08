"""
knowledge_extractor.py
======================
Enhanced domain knowledge extractor for CPT corpus generation.

Extracts the following assets from parsed documents:
  1.  Abbreviations & acronyms  (original + regex-expanded)
  2.  Key technical / domain terms
  3.  Named entities  (people, organisations, regulations, locations)
  4.  Structured definitions  (term → definition pairs)
  5.  Tables  (as dict records AND as prose sentences)
  6.  Procedures & workflows  (numbered/bulleted step sequences)
  7.  Regulatory & policy references  (acts, circulars, standards)
  8.  Contact & URL metadata  (emails, phone numbers, URLs)
  9.  Document outline  (section titles / headings hierarchy)
 10.  Contextual snippets  (±N-word windows around key terms)

Every extracted asset is also converted into *natural-language sentences*
that can be fed directly into the training corpus.
"""

import re
from typing import List, Dict, Set, Optional, Tuple  # noqa: F401
from collections import Counter, defaultdict

import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize, sent_tokenize

from src.utils import setup_logger, extract_abbreviations, extract_technical_terms

logger = setup_logger(__name__)

# ── NLTK bootstrap ────────────────────────────────────────────────────────────
def _ensure_nltk(resource: str, package: str) -> None:
    """Download an NLTK package if the resource is missing or its path is broken."""
    try:
        nltk.data.find(resource)
    except (LookupError, OSError):
        nltk.download(package, quiet=True)

_ensure_nltk("tokenizers/punkt",      "punkt")
_ensure_nltk("corpora/stopwords",     "stopwords")

# punkt_tab is required by newer NLTK versions; silently skip on older ones
try:
    _ensure_nltk("tokenizers/punkt_tab", "punkt_tab")
except Exception:
    pass


# ═════════════════════════════════════════════════════════════════════════════
#  Compiled regex patterns (module-level for performance)
# ═════════════════════════════════════════════════════════════════════════════

# Abbreviation patterns
# ABC (Long Form) — expansion must be plain words, no markdown/special chars
_ABBR_PAREN_RE = re.compile(
    r'\b([A-Z]{2,10})\s*\('          # uppercase abbr
    r'([A-Za-z][A-Za-z0-9 ,\.\-]{3,79})'  # expansion: starts with letter, plain chars only
    r'\)'
)
# Long Form (ABC) — expansion must end cleanly before the paren
_EXPAND_PAREN_RE = re.compile(
    r'(?<![#\|\*`])'                  # not preceded by markdown chars
    r'([A-Z][A-Za-z0-9 ,\.\-]{3,59}?)'   # expansion: title-case phrase
    r'\s*\b([A-Z]{2,10})\b'           # abbr (no parens required — handled by caller)
)
# Stricter form used in the extraction loop: Long Form (ABC)
_EXPAND_PAREN_STRICT_RE = re.compile(
    r'(?<![#\|])'
    r'([A-Z][A-Za-z][A-Za-z0-9 &\.\,\-]{2,58}?)'   # expansion
    r'\s*\(\s*([A-Z]{2,10})\s*\)'                    # (ABC)
)

# Characters that disqualify an abbreviation expansion (markdown / table artifacts)
_ABBR_NOISE_RE = re.compile(r'[#|`*_\[\]>\\]')

# Named entity patterns
_PERSON_RE  = re.compile(r'\b(?:Mr\.|Ms\.|Mrs\.|Dr\.|Prof\.)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)')
_ORG_RE     = re.compile(r'\b([A-Z][A-Za-z&\s]{2,40}(?:Ltd|Inc|Corp|Co\.|LLP|Pvt|Limited|Authority|Commission|Exchange|Board|Bureau|Institute|Association))\b')
_REGULATION_RE = re.compile(r'\b(SEBI|RBI|NSE|BSE|MCX|NCDEX|IRDAI|AMFI|FEMA|PMLA)\b')
_CIRCULAR_RE = re.compile(
    # Must be followed by a meaningful identifier (not a bare preposition/conjunction)
    r'\b(?:circular|notification|regulation|act|bylaw|guideline)s?'
    r'\s+(?:no\.?\s*)?'
    r'(?!(?:as|for|of|to|in|on|by|and|or|the)\b)'   # exclude noise words
    r'([A-Z0-9][A-Z0-9/\-]{1,}|[A-Za-z]{4,}[\w/\-]*)',  # needs a real identifier
    re.IGNORECASE
)
_STANDARD_RE   = re.compile(r'\b(?:ISO|RFC|IEEE|ANSI|NIST|IEC)\s*[\d\-]+\b')

# Contact info
_EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}')
_PHONE_RE = re.compile(r'(?:\+91[\-\s]?)?(?:\d{3}[\-\s]?\d{8}|\d{10,11}|\d{2,4}[\-\s]\d{6,8})')
_URL_RE   = re.compile(r'https?://(?:www\.)?[\w\-\.]+\.[a-z]{2,}(?:/[\w\-\./?%&=]*)?')

# Structural markers
_HEADING_MD_RE  = re.compile(r'^(#{1,4})\s+(.+)', re.MULTILINE)
_SECTION_CAPS_RE = re.compile(r'^([A-Z][A-Z\s]{4,60}):?\s*$', re.MULTILINE)
_NUMBERED_STEP_RE = re.compile(r'^\s*(\d+[\.\)]|[a-z][\.\)]|[ivxlIVXL]+[\.\)])\s+(.+)', re.MULTILINE)
_BULLET_STEP_RE   = re.compile(r'^\s*[-•*]\s+(.+)', re.MULTILINE)

# Table (Markdown pipe-table rows)
_TABLE_ROW_RE    = re.compile(r'^\|(.+)\|$', re.MULTILINE)
_TABLE_SEP_RE    = re.compile(r'^\|[\s\-|:]+\|$', re.MULTILINE)

# Definition patterns  ("Term means/refers to/is defined as …")
_DEFN_COLON_RE  = re.compile(r'^([A-Z][^\n:]{2,60}):\s{0,4}([A-Z][^\n]{20,})', re.MULTILINE)
_DEFN_VERB_RE   = re.compile(
    r'(?P<term>[A-Z][a-zA-Z\s]{2,40})'
    r'\s+(?:means|refers to|is defined as|shall mean|denotes)\s+'
    r'(?P<definition>[^.]{20,200}\.)',
    re.IGNORECASE
)

# TAT / time patterns
_TAT_RE = re.compile(r'\b(\d+)\s*(hours?|days?|working days?|business days?|weeks?|months?)\b', re.IGNORECASE)

# Regulatory references  (e.g. "under the SEBI/Exchange rules, regulations, byelaws")
_REG_REF_RE = re.compile(
    r'(?:under|as per|pursuant to|in accordance with)\s+(?:the\s+)?([A-Z][^\n,;]{5,80})',
    re.IGNORECASE
)


# ═════════════════════════════════════════════════════════════════════════════
#  KnowledgeExtractor
# ═════════════════════════════════════════════════════════════════════════════

class KnowledgeExtractor:
    """
    Extracts structured, corpus-ready knowledge from parsed documents.

    All extraction methods return raw data structures AND helper methods
    convert them to natural-language sentences for direct corpus inclusion.
    """

    # Domain-agnostic noise words that slip past NLTK's stop list
    _EXTRA_STOP = {
        # conjunctions / prepositions / particles
        "also","upon","shall","must","should","would","could","hence","thus",
        "thereof","therein","thereto","hereby","herein","hereof","wherein",
        "whereas","whether","within","without","towards","despite","although",
        # vague nouns that carry no domain signal
        "point","points","touch","level","levels","item","items","matter",
        "nature","manner","basis","case","cases","purpose","purposes","means",
        "kind","type","types","form","forms","part","parts","area","areas",
        "place","places","thing","things","issue","issues","aspect","aspects",
        "factor","factors","terms","ways","view","views","note","notes",
        # temporal / quantitative generics
        "days","hours","weeks","months","years","times","date","dates","period",
        "time","number","numbers","amount","total","rate","rates","same","said",
        # document / text structure words
        "section","clause","para","paragraph","page","chapter","appendix","annex",
        "table","list","figure","note","refer","reference","above","below",
        # common verbs turned nouns
        "receipt","review","action","actions","approval","request","requests",
        "response","result","results","report","reports","status","update",
    }

    def __init__(self, min_term_freq: int = 2, max_terms: int = 100):
        self.min_term_freq = min_term_freq
        self.max_terms = max_terms
        self.stop_words = set(stopwords.words("english")) | self._EXTRA_STOP
        logger.info("KnowledgeExtractor (enhanced) initialized")

    # ─────────────────────────────────────────────────────────────────────────
    #  1.  Abbreviations
    # ─────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _clean_abbr_text(text: str) -> str:
        """
        Strip markdown syntax before abbreviation scanning so patterns like
        '# Standard Operating Procedure (SOP)' don't produce dirty expansions.
        Removes: heading markers, pipe-table chars, bold/italic markers, backticks.
        """
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)  # ## headings
        text = re.sub(r'[|`*_]', ' ', text)                          # table/markdown chars
        text = re.sub(r'\s{2,}', ' ', text)
        return text

    @staticmethod
    def _valid_expansion(expansion: str) -> bool:
        """
        Return True only if the expansion string looks like real prose,
        not a markdown artefact, table separator, or single-letter fragment.
        """
        exp = expansion.strip()
        if len(exp) < 4:
            return False
        if _ABBR_NOISE_RE.search(exp):          # contains markdown chars
            return False
        if re.match(r'^[^A-Za-z]', exp):        # doesn't start with a letter
            return False
        if len(exp.split()) < 1:                 # must have at least one word
            return False
        # Expansion should have mostly alphabetic content
        alpha_ratio = sum(c.isalpha() or c == ' ' for c in exp) / len(exp)
        return alpha_ratio >= 0.7

    def extract_abbreviations_from_docs(self, documents: List[Dict]) -> Dict[str, str]:
        """
        Extract abbreviations and their expansions from all documents.
        Cleans markdown artefacts before scanning and validates every match.
        """
        logger.info("Extracting abbreviations …")
        merged: Dict[str, str] = {}

        for doc in documents:
            raw = doc.get("raw_text", doc.get("text", ""))
            clean = self._clean_abbr_text(raw)

            # Pattern A: "Long Form (ABC)" — most reliable signal
            for expansion, abbr in _EXPAND_PAREN_STRICT_RE.findall(clean):
                exp = self._sanitise_expansion(abbr, expansion)
                if abbr not in merged and exp and self._valid_expansion(exp):
                    merged[abbr] = exp

            # Pattern B: "ABC (Long Form)"
            for abbr, expansion in _ABBR_PAREN_RE.findall(clean):
                exp = self._sanitise_expansion(abbr, expansion)
                if abbr not in merged and exp and self._valid_expansion(exp):
                    if len(exp.split()) >= 2:
                        merged[abbr] = exp

        # Post-filter: remove single-char abbreviations and numeric-only expansions
        merged = {
            k: v for k, v in merged.items()
            if len(k) >= 2 and not v.strip().isdigit()
        }

        logger.info(f"  Found {len(merged)} abbreviations")
        return merged

    @staticmethod
    def _sanitise_expansion(abbr: str, expansion: str) -> str:
        """
        Clean an expansion string:
        - Strip leading/trailing whitespace and stray punctuation.
        - Remove the abbreviation itself if it appears at the start of the
          expansion (e.g. "SOP Standard Operating Procedure" → "Standard …").
        """
        exp = expansion.strip().rstrip(" -—,.")
        # Remove abbr prefix: "SOP Standard …" → "Standard …"
        prefix_re = re.compile(r'^\s*' + re.escape(abbr) + r'\s+', re.IGNORECASE)
        exp = prefix_re.sub('', exp).strip()
        return exp

    def abbreviations_to_sentences(self, abbreviations: Dict[str, str]) -> List[str]:
        """Convert abbreviation dict to corpus-ready sentences."""
        sentences = []
        for abbr, expansion in abbreviations.items():
            sentences.append(
                f"{abbr} stands for {expansion}. "
                f"The term {abbr} ({expansion}) is used as a shorthand in this domain."
            )
        return sentences

    # ─────────────────────────────────────────────────────────────────────────
    #  2.  Key Terms
    # ─────────────────────────────────────────────────────────────────────────

    def extract_key_terms(self, documents: List[Dict]) -> List[str]:
        """
        Extract frequent, meaningful domain terms.
        Words are accepted only if they pass a length + stopword + quality gate,
        making this method document-agnostic.
        """
        logger.info("Extracting key terms …")
        all_terms: List[str] = []

        for doc in documents:
            text = doc.get("text", "")
            # Structural technical terms (CamelCase, ACRONYMS, hyphen-terms)
            all_terms.extend(extract_technical_terms(text, self.min_term_freq))

            # Single-token candidates from the plain text
            for word in word_tokenize(text):
                w = word.lower()
                if (
                    word.isalpha()            # letters only — skip "48", "2024", etc.
                    and len(w) >= 5           # 5+ chars to avoid "days", "form", etc.
                    and w not in self.stop_words
                    and not w.endswith("ing") # gerunds rarely domain-specific alone
                    and not w.endswith("tion") or len(w) > 8  # allow longer -tion words
                ):
                    all_terms.append(w)

        freq = Counter(all_terms)
        top = [t for t, f in freq.most_common(self.max_terms * 2) if f >= self.min_term_freq]
        domain = self._filter_domain_terms(top, freq)
        logger.info(f"  Found {len(domain[:self.max_terms])} key terms")
        return domain[: self.max_terms]

    def _filter_domain_terms(self, terms: List[str], freq: Counter) -> List[str]:
        """Keep terms that carry domain signal: capitalized, hyphenated, or uncommon."""
        common_generic = {
            "system","process","data","information","management",
            "service","business","user","application","software",
            "general","specific","certain","various","different",
            "following","example","include","including","provide",
            "ensure","required","complete","available","relevant",
        }
        filtered = []
        for t in terms:
            if t.lower() in common_generic:
                continue
            # Keep: has uppercase (acronym / proper noun), hyphen, digit, or is long
            if (
                any(c.isupper() for c in t)
                or "-" in t
                or any(c.isdigit() for c in t)
                or len(t) >= 7              # longer words are more domain-specific
            ):
                filtered.append(t)
        return filtered

    # ─────────────────────────────────────────────────────────────────────────
    #  3.  Named Entities
    # ─────────────────────────────────────────────────────────────────────────

    def extract_named_entities(self, documents: List[Dict]) -> Dict[str, List[str]]:
        """
        Extract people, organisations, regulators, standards, and
        regulatory references from all documents.
        """
        logger.info("Extracting named entities …")
        entities: Dict[str, Set[str]] = defaultdict(set)

        for doc in documents:
            text = doc.get("raw_text", doc.get("text", ""))

            for m in _PERSON_RE.finditer(text):
                entities["people"].add(m.group(1).strip())

            for m in _ORG_RE.finditer(text):
                entities["organisations"].add(m.group(1).strip())

            for m in _REGULATION_RE.finditer(text):
                entities["regulators"].add(m.group(0).strip())

            for m in _STANDARD_RE.finditer(text):
                entities["standards"].add(m.group(0).strip())

            for m in _REG_REF_RE.finditer(text):
                entities["regulatory_references"].add(m.group(1).strip())

            for m in _CIRCULAR_RE.finditer(text):
                entities["circulars"].add(m.group(0).strip())

        result = {k: sorted(v) for k, v in entities.items()}
        for k, v in result.items():
            logger.info(f"  {k}: {len(v)} items")
        return result

    def entities_to_sentences(self, entities: Dict[str, List[str]]) -> List[str]:
        """Convert named entity lists to corpus-ready sentences."""
        sentences: List[str] = []

        for person in entities.get("people", []):
            sentences.append(f"{person} is a named individual mentioned in this document.")

        for org in entities.get("organisations", []):
            sentences.append(
                f"{org} is an organisation referenced in the document. "
                f"It plays a role in the domain described."
            )

        for reg in entities.get("regulators", []):
            sentences.append(
                f"{reg} is a regulatory body relevant to this domain. "
                f"Compliance with {reg} rules and guidelines is required."
            )

        for ref in entities.get("regulatory_references", []):
            sentences.append(f"The document references the following regulatory provision: {ref}.")

        return sentences

    # ─────────────────────────────────────────────────────────────────────────
    #  4.  Structured Definitions
    # ─────────────────────────────────────────────────────────────────────────

    # Headers that mark a table-of-contents table (not a definition table)
    _TOC_HEADER_RE = re.compile(
        r'\b(page\s*no\.?|page|contents|sl\.?\s*no\.?|sr\.?\s*no\.?)\b',
        re.IGNORECASE
    )
    # Values that look like page numbers or roman numerals only
    _PAGE_VAL_RE = re.compile(r'^\s*(?:\d{1,3}(?:-\d{1,3})?|[IVXivx]+)\s*$')

    def _is_toc_table(self, table: Dict) -> bool:
        """
        Return True if the table looks like a Table of Contents:
        - Any header contains 'page' or is a plain index counter, OR
        - More than half the rows have a page-number-like value in any column.
        """
        headers = table.get("headers", [])
        rows    = table.get("rows", [])

        # Header check
        if any(self._TOC_HEADER_RE.search(h) for h in headers):
            return True

        # Value check: if any column has ≥50% page-number-like values
        for h in headers:
            vals = [row.get(h, "") for row in rows if row.get(h, "").strip()]
            if not vals:
                continue
            page_like = sum(1 for v in vals if self._PAGE_VAL_RE.match(v))
            if page_like / len(vals) >= 0.5:
                return True

        return False

    def extract_definitions(self, documents: List[Dict]) -> List[Dict[str, str]]:
        """
        Extract explicit term-definition pairs from documents.

        Sources (in priority order):
          A. Verb-style prose: "Query means …", "X is defined as …"
          B. Markdown tables where a column is detected as the 'term' column
             and another as the 'definition' column — using header-name heuristics
             and value-length analysis rather than hard-coded column indices.
        """
        logger.info("Extracting structured definitions …")
        definitions: List[Dict[str, str]] = []
        seen_terms: Set[str] = set()

        for doc in documents:
            text = doc.get("raw_text", doc.get("text", ""))

            # ── Source A: verb-pattern prose ─────────────────────────────────
            for m in _DEFN_VERB_RE.finditer(text):
                term = m.group("term").strip()
                defn = m.group("definition").strip()
                if term not in seen_terms and len(defn) > 20:
                    definitions.append({"term": term, "definition": defn, "source": "verb_pattern"})
                    seen_terms.add(term)

            # ── Source B: tables ──────────────────────────────────────────────
            for tbl in self._parse_markdown_tables(text):
                if self._is_toc_table(tbl):          # skip TOC / index tables
                    continue
                term_col, defn_col = self._detect_term_defn_columns(tbl)
                if term_col is None or defn_col is None:
                    continue
                for row in tbl["rows"]:
                    term = row.get(term_col, "").strip()
                    defn = row.get(defn_col, "").strip()
                    # Pull any additional detail columns into the definition
                    extra_cols = [
                        h for h in tbl["headers"]
                        if h not in (term_col, defn_col)
                        and h.strip() and not re.match(r'^(sl|no|sr|#)\s*\.?$', h, re.I)
                    ]
                    extras = " ".join(row.get(h, "").strip() for h in extra_cols if row.get(h, "").strip())
                    if extras:
                        defn = f"{defn} {extras}".strip()

                    if (
                        term and defn
                        and len(term) < 80
                        and len(defn) > 15
                        and term not in seen_terms
                        and not re.match(r'^[-\s:]+$', term)
                        and not re.match(r'^(sl|no|sr|category|type|field)$', term, re.I)
                    ):
                        definitions.append({"term": term, "definition": defn, "source": "table_row"})
                        seen_terms.add(term)

        logger.info(f"  Found {len(definitions)} definitions")
        return definitions

    # ── Column detection helpers ──────────────────────────────────────────────

    # Header keywords that strongly signal a "term/key" column
    _TERM_HEADER_HINTS = re.compile(
        r'\b(category|type|name|term|field|parameter|item|key|concept|'
        r'abbreviation|abbr|acronym|attribute|property|label|title|subject)\b',
        re.IGNORECASE
    )
    # Header keywords that strongly signal a "definition/value" column
    _DEFN_HEADER_HINTS = re.compile(
        r'\b(definition|description|meaning|explanation|detail|details|'
        r'value|content|note|notes|remark|remarks|summary)\b',
        re.IGNORECASE
    )

    def _detect_term_defn_columns(
        self, table: Dict
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Determine which columns in a table hold 'terms' and 'definitions'.

        Strategy (applied in order):
          1. Header-name heuristics — look for known keywords.
          2. Value-length analysis  — the term column tends to have the shortest
             average cell length; the definition column the longest.
          3. Fallback               — col[0]=term, col[1]=definition for 2-col tables.

        Skips index / numbering columns (Sl No, Sr, #, etc.).
        """
        headers = table.get("headers", [])
        rows    = table.get("rows", [])
        if len(headers) < 2 or not rows:
            return None, None

        # Drop index-style columns from consideration
        _INDEX_RE = re.compile(r'^\s*(sl\.?\s*no\.?|sr\.?\s*no\.?|#|s\.no|index)\s*$', re.IGNORECASE)
        candidate_headers = [h for h in headers if not _INDEX_RE.match(h)]
        if len(candidate_headers) < 2:
            return None, None

        term_col: Optional[str] = None
        defn_col: Optional[str] = None

        # 1. Header-name heuristics
        for h in candidate_headers:
            if term_col is None and self._TERM_HEADER_HINTS.search(h):
                term_col = h
            if defn_col is None and self._DEFN_HEADER_HINTS.search(h):
                defn_col = h

        # 2. Value-length analysis (if heuristics didn't resolve both)
        if term_col is None or defn_col is None:
            avg_len: Dict[str, float] = {}
            for h in candidate_headers:
                vals = [row.get(h, "") for row in rows]
                non_empty = [v for v in vals if v.strip()]
                avg_len[h] = sum(len(v) for v in non_empty) / max(len(non_empty), 1)

            sorted_by_len = sorted(candidate_headers, key=lambda h: avg_len[h])
            # Shortest avg → term; Longest avg → definition
            if term_col is None:
                term_col = sorted_by_len[0]
            if defn_col is None:
                # Pick the longest that isn't the term column
                for h in reversed(sorted_by_len):
                    if h != term_col:
                        defn_col = h
                        break

        # Sanity: don't use the same column for both
        if term_col == defn_col:
            defn_col = None

        return term_col, defn_col

    def definitions_to_sentences(self, definitions: List[Dict[str, str]]) -> List[str]:
        """Convert definition records to corpus-ready sentences."""
        sentences: List[str] = []
        for d in definitions:
            term = d["term"]
            defn = d["definition"].rstrip(".")
            sentences.append(f"{term} is defined as: {defn}.")
            sentences.append(
                f"In this context, the term '{term}' refers to {defn.lower()}."
            )
        return sentences

    # ─────────────────────────────────────────────────────────────────────────
    #  5.  Tables
    # ─────────────────────────────────────────────────────────────────────────

    def extract_tables(self, documents: List[Dict]) -> List[Dict]:
        """
        Parse Markdown pipe-tables from document text into structured records.
        Returns a list of table dicts with 'headers' and 'rows'.
        """
        logger.info("Extracting tables …")
        all_tables: List[Dict] = []

        for doc in documents:
            text = doc.get("text", "")
            tables = self._parse_markdown_tables(text)
            for tbl in tables:
                tbl["source_doc"] = doc.get("metadata", {}).get("filename", "unknown")
            all_tables.extend(tables)

        logger.info(f"  Found {len(all_tables)} tables")
        return all_tables

    def _parse_markdown_tables(self, text: str) -> List[Dict]:
        """Parse all Markdown pipe tables from a text block."""
        tables: List[Dict] = []
        lines = text.splitlines()
        i = 0

        while i < len(lines):
            line = lines[i].strip()
            # Detect header row (starts and ends with |, no --- cells)
            if _TABLE_ROW_RE.match(line) and i + 1 < len(lines):
                sep_line = lines[i + 1].strip()
                if _TABLE_SEP_RE.match(sep_line):
                    headers = [c.strip() for c in line.strip("|").split("|")]
                    rows: List[Dict] = []
                    j = i + 2
                    while j < len(lines):
                        row_line = lines[j].strip()
                        if not _TABLE_ROW_RE.match(row_line):
                            break
                        cells = [c.strip() for c in row_line.strip("|").split("|")]
                        # Pad / trim to header length
                        cells = (cells + [""] * len(headers))[: len(headers)]
                        rows.append(dict(zip(headers, cells)))
                        j += 1
                    if rows:
                        tables.append({"headers": headers, "rows": rows})
                    i = j
                    continue
            i += 1

        return tables

    def _extract_table_rows(self, text: str) -> List[List[str]]:
        """Return raw cell lists for all table rows (header + data)."""
        rows: List[List[str]] = []
        for line in text.splitlines():
            line = line.strip()
            if _TABLE_ROW_RE.match(line) and not _TABLE_SEP_RE.match(line):
                rows.append([c.strip() for c in line.strip("|").split("|")])
        return rows

    def tables_to_sentences(self, tables: List[Dict]) -> List[str]:
        """
        Convert each table row into a natural-language sentence
        using the column headers as context labels.
        """
        sentences: List[str] = []

        for tbl in tables:
            headers = tbl.get("headers", [])
            for row in tbl.get("rows", []):
                parts = []
                for h in headers:
                    val = row.get(h, "").strip()
                    if val and h.strip() and not re.match(r'^[-\s]+$', h):
                        parts.append(f"{h} is {val}")
                if len(parts) >= 2:
                    sentences.append("; ".join(parts) + ".")

        return sentences

    # ─────────────────────────────────────────────────────────────────────────
    #  6.  Procedures & Workflows
    # ─────────────────────────────────────────────────────────────────────────

    def extract_procedures(self, documents: List[Dict]) -> List[Dict]:
        """
        Extract numbered/bulleted procedural sequences.
        Groups consecutive step-lines under the nearest section heading.
        """
        logger.info("Extracting procedures …")
        procedures: List[Dict] = []

        for doc in documents:
            text = doc.get("text", "")
            procs = self._parse_procedures(text)
            for p in procs:
                p["source_doc"] = doc.get("metadata", {}).get("filename", "unknown")
            procedures.extend(procs)

        logger.info(f"  Found {len(procedures)} procedure blocks")
        return procedures

    def _parse_procedures(self, text: str) -> List[Dict]:
        """
        Slide a window over lines; collect runs of numbered/bulleted steps
        and attribute them to the nearest preceding heading.

        Key behaviour changes vs naive approach:
        - Blank lines between steps do NOT flush the current sequence; they are
          normal in PDFs/markdown where each step wraps onto a new paragraph.
        - Continuation lines (non-blank, no step marker, no heading) are appended
          to the last captured step if we are inside an active sequence.
        - A new heading OR a long prose paragraph (>120 chars, no step marker)
          that appears AFTER at least one step has been collected triggers a flush.
        """
        lines = text.splitlines()
        procedures: List[Dict] = []
        current_heading = "General"
        current_steps: List[str] = []
        blank_streak = 0          # consecutive blank lines seen since last step

        def _flush():
            nonlocal current_steps
            if len(current_steps) >= 2:
                procedures.append({
                    "heading": current_heading,
                    "steps": list(current_steps),
                })
            current_steps = []

        for line in lines:
            stripped = line.strip()

            # ── Heading detection ──────────────────────────────────────────
            hm = _HEADING_MD_RE.match(stripped)
            if hm:
                _flush()
                current_heading = hm.group(2).strip()
                blank_streak = 0
                continue

            caps_m = _SECTION_CAPS_RE.match(stripped)
            if caps_m:
                _flush()
                current_heading = caps_m.group(1).strip().title()
                blank_streak = 0
                continue

            # ── Blank line ─────────────────────────────────────────────────
            if not stripped:
                blank_streak += 1
                # Flush only if we've seen 2+ consecutive blanks — a genuine
                # section break, not a wrapped-paragraph gap between steps.
                if blank_streak >= 2 and current_steps:
                    _flush()
                continue

            blank_streak = 0   # reset on any non-blank line

            # ── Numbered step ──────────────────────────────────────────────
            num_m = _NUMBERED_STEP_RE.match(line)
            if num_m:
                current_steps.append(num_m.group(2).strip())
                continue

            # ── Bullet step ───────────────────────────────────────────────
            bul_m = _BULLET_STEP_RE.match(line)
            if bul_m:
                current_steps.append(bul_m.group(1).strip())
                continue

            # ── Continuation line (mid-sequence) ──────────────────────────
            # Append to last step if we're inside an active sequence and the
            # line is short (genuine wrap), not a new prose paragraph.
            if current_steps and len(stripped) < 120:
                current_steps[-1] = current_steps[-1] + " " + stripped
                continue

            # ── Prose paragraph — flush if we had steps ───────────────────
            if current_steps:
                _flush()

        _flush()   # end of document

        return procedures

    def procedures_to_sentences(self, procedures: List[Dict]) -> List[str]:
        """Convert procedure blocks to corpus-ready paragraphs."""
        sentences: List[str] = []
        for proc in procedures:
            heading = proc["heading"]
            steps   = proc["steps"]
            intro   = f"The procedure for '{heading}' involves the following steps: "
            body    = " ".join(
                f"Step {i+1}: {step}" for i, step in enumerate(steps)
            )
            sentences.append(intro + body)
        return sentences

    # ─────────────────────────────────────────────────────────────────────────
    #  7.  TAT / Time Constraints
    # ─────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _clean_tat_sentence(sent: str) -> str:
        """
        Strip markdown table syntax and excessive whitespace from a TAT sentence
        so raw pipe-table rows don't appear in corpus output.
        """
        # Remove pipe characters and leading/trailing dashes (table separators)
        cleaned = re.sub(r'\|', ' ', sent)
        cleaned = re.sub(r'\s*---+\s*', ' ', cleaned)
        # Collapse multiple spaces/newlines
        cleaned = re.sub(r'[ \t]{2,}', ' ', cleaned)
        cleaned = re.sub(r'\n+', ' ', cleaned)
        return cleaned.strip()

    def extract_tat_rules(self, documents: List[Dict]) -> List[str]:
        """
        Extract sentences that contain turnaround-time or time-limit information.
        These are high-value corpus entries for compliance-oriented SLMs.
        """
        logger.info("Extracting TAT / time rules …")
        tat_sentences: List[str] = []

        for doc in documents:
            # Use raw_text for sentence tokenisation — it's cleaner than markdown
            text = doc.get("raw_text", doc.get("text", ""))
            # Pre-strip table pipes so sent_tokenize doesn't choke on them
            text_clean = re.sub(r'\|[^\n]*\|', lambda m: m.group(0).replace('|', ' '), text)

            for sent in sent_tokenize(text_clean):
                if _TAT_RE.search(sent) and len(sent) > 30:
                    cleaned = self._clean_tat_sentence(sent)
                    if cleaned and len(cleaned) > 20:
                        tat_sentences.append(cleaned)

        # Deduplicate while preserving order
        tat_sentences = list(dict.fromkeys(tat_sentences))
        logger.info(f"  Found {len(tat_sentences)} TAT rules")
        return tat_sentences

    # ─────────────────────────────────────────────────────────────────────────
    #  8.  Contact & URL Metadata
    # ─────────────────────────────────────────────────────────────────────────

    def extract_contact_info(self, documents: List[Dict]) -> Dict[str, List[str]]:
        """Extract emails, phone numbers, and URLs from all documents."""
        logger.info("Extracting contact info …")
        contact: Dict[str, Set[str]] = {"emails": set(), "phones": set(), "urls": set()}

        for doc in documents:
            text = doc.get("raw_text", doc.get("text", ""))
            contact["emails"].update(_EMAIL_RE.findall(text))
            contact["phones"].update(_PHONE_RE.findall(text))
            contact["urls"].update(_URL_RE.findall(text))
            # Also pull pre-extracted URLs from the parser
            contact["urls"].update(doc.get("urls", []))

        result = {k: sorted(v) for k, v in contact.items()}
        logger.info(f"  emails={len(result['emails'])}  phones={len(result['phones'])}  urls={len(result['urls'])}")
        return result

    def contact_info_to_sentences(self, contact: Dict[str, List[str]]) -> List[str]:
        """Convert contact info to corpus-ready sentences."""
        sentences: List[str] = []
        for email in contact.get("emails", []):
            sentences.append(f"The contact email address for this organisation is {email}.")
        for url in contact.get("urls", []):
            sentences.append(f"More information is available at the following URL: {url}.")
        return sentences

    # ─────────────────────────────────────────────────────────────────────────
    #  9.  Document Outline (Section Headings)
    # ─────────────────────────────────────────────────────────────────────────

    def extract_document_outline(self, documents: List[Dict]) -> List[Dict]:
        """
        Extract the hierarchical section structure from each document.
        Useful for generating topic-focused corpus entries.
        """
        logger.info("Extracting document outlines …")
        outlines: List[Dict] = []

        for doc in documents:
            text = doc.get("text", "")
            sections: List[Dict] = []

            for m in _HEADING_MD_RE.finditer(text):
                level = len(m.group(1))   # number of '#' chars
                title = m.group(2).strip()
                sections.append({"level": level, "title": title})

            for m in _SECTION_CAPS_RE.finditer(text):
                title = m.group(1).strip().title()
                if not any(s["title"].lower() == title.lower() for s in sections):
                    sections.append({"level": 2, "title": title})

            if sections:
                outlines.append({
                    "filename": doc.get("metadata", {}).get("filename", "unknown"),
                    "sections": sections,
                })

        logger.info(f"  Extracted outlines from {len(outlines)} documents")
        return outlines

    def outline_to_sentences(self, outlines: List[Dict]) -> List[str]:
        """Convert document outlines to corpus-ready sentences."""
        sentences: List[str] = []
        for outline in outlines:
            fname = outline["filename"]
            titles = [s["title"] for s in outline["sections"]]
            if titles:
                sentences.append(
                    f"The document '{fname}' covers the following topics: "
                    + ", ".join(titles) + "."
                )
        return sentences

    # ─────────────────────────────────────────────────────────────────────────
    # 10.  Contextual Snippets
    # ─────────────────────────────────────────────────────────────────────────

    def extract_contextual_snippets(
        self,
        documents: List[Dict],
        terms: List[str],
        context_window: int = 120,
        max_per_term: int = 3,
    ) -> Dict[str, List[str]]:
        """Extract ±context_window-char windows around each key term."""
        logger.info("Extracting contextual snippets …")
        snippets: Dict[str, List[str]] = {t: [] for t in terms}

        for doc in documents:
            text = doc.get("text", "")
            for term in terms:
                pattern = re.compile(r"\b" + re.escape(term) + r"\b", re.IGNORECASE)
                for m in pattern.finditer(text):
                    start = max(0, m.start() - context_window)
                    end   = min(len(text), m.end() + context_window)
                    snip  = text[start:end].strip()
                    if len(snip) > 50:
                        snippets[term].append(snip)

        # Deduplicate and cap
        for term in snippets:
            snippets[term] = list(dict.fromkeys(snippets[term]))[:max_per_term]

        logger.info(f"  Snippets collected for {len(snippets)} terms")
        return snippets

    # ─────────────────────────────────────────────────────────────────────────
    #  Master builder
    # ─────────────────────────────────────────────────────────────────────────

    def build_knowledge_base(self, documents: List[Dict]) -> Dict:
        """
        Run all extractors and assemble a unified knowledge base dict.

        Structure
        ---------
        {
          abbreviations:         {abbr: expansion, …}
          key_terms:             [str, …]
          named_entities:        {category: [str, …], …}
          definitions:           [{term, definition, source}, …]
          tables:                [{headers, rows, source_doc}, …]
          procedures:            [{heading, steps, source_doc}, …]
          tat_rules:             [str, …]
          contact_info:          {emails, phones, urls}
          document_outlines:     [{filename, sections}, …]
          contextual_snippets:   {term: [snippet, …], …}
          urls:                  [str, …]          ← backward-compat key
          corpus_sentences:      [str, …]          ← ready-to-train sentences
        }
        """
        logger.info("=" * 60)
        logger.info("Building enhanced knowledge base …")
        logger.info("=" * 60)

        # ── Run all extractors ────────────────────────────────────────────────
        abbreviations    = self.extract_abbreviations_from_docs(documents)
        key_terms        = self.extract_key_terms(documents)
        named_entities   = self.extract_named_entities(documents)
        definitions      = self.extract_definitions(documents)
        tables           = self.extract_tables(documents)
        procedures       = self.extract_procedures(documents)
        tat_rules        = self.extract_tat_rules(documents)
        contact_info     = self.extract_contact_info(documents)
        outlines         = self.extract_document_outline(documents)
        snippets         = self.extract_contextual_snippets(documents, key_terms[:40])

        # ── Assemble corpus sentences from every extraction ───────────────────
        corpus_sentences: List[str] = []
        corpus_sentences.extend(self.abbreviations_to_sentences(abbreviations))
        corpus_sentences.extend(self.definitions_to_sentences(definitions))
        corpus_sentences.extend(self.tables_to_sentences(tables))
        corpus_sentences.extend(self.procedures_to_sentences(procedures))
        corpus_sentences.extend(tat_rules)                          # already sentences
        corpus_sentences.extend(self.entities_to_sentences(named_entities))
        corpus_sentences.extend(self.contact_info_to_sentences(contact_info))
        corpus_sentences.extend(self.outline_to_sentences(outlines))

        # Add contextual snippets directly (they are raw text windows)
        for snip_list in snippets.values():
            corpus_sentences.extend(snip_list)

        # Deduplicate while preserving order
        seen: Set[str] = set()
        unique_sentences: List[str] = []
        for s in corpus_sentences:
            norm = s.strip()
            if norm and norm not in seen:
                seen.add(norm)
                unique_sentences.append(norm)

        # ── Collect all URLs (backward-compat key) ────────────────────────────
        all_urls = list(set(
            contact_info.get("urls", [])
            + [u for doc in documents for u in doc.get("urls", [])]
        ))

        kb = {
            "abbreviations":      abbreviations,
            "key_terms":          key_terms,
            "named_entities":     named_entities,
            "definitions":        definitions,
            "tables":             tables,
            "procedures":         procedures,
            "tat_rules":          tat_rules,
            "contact_info":       contact_info,
            "document_outlines":  outlines,
            "contextual_snippets": snippets,
            "urls":               all_urls,
            "corpus_sentences":   unique_sentences,
        }

        # ── Summary log ──────────────────────────────────────────────────────
        logger.info("Knowledge base built successfully:")
        logger.info(f"  abbreviations     : {len(abbreviations)}")
        logger.info(f"  key_terms         : {len(key_terms)}")
        logger.info(f"  named_entities    : {sum(len(v) for v in named_entities.values())}")
        logger.info(f"  definitions       : {len(definitions)}")
        logger.info(f"  tables            : {len(tables)}")
        logger.info(f"  procedures        : {len(procedures)}")
        logger.info(f"  tat_rules         : {len(tat_rules)}")
        logger.info(f"  urls              : {len(all_urls)}")
        logger.info(f"  corpus_sentences  : {len(unique_sentences)}")

        return kb


# ═════════════════════════════════════════════════════════════════════════════
#  Quick smoke-test
# ═════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    SAMPLE_TEXT = """
# SOP

## Standard Operating Procedure (SOP) document for

## handling Customer Complaints

Version 1.1

---

CONTENTS:


| Sl No | Contents | Page No |
| --- | --- | --- |
| I | Introduction | 3 |
| II | Objective | 3 |
| III | Definition of Query, Request & Complaint | 3-4 |
| IV | Handling of Customer Complaints. | 5 |
| V | Turn Around Time [TAT] / Escalation Matrix | 6 |
| VI | Root Cause Analysis & Driving Process Improvements | 6 |


Website URL


| SR No | Description | URL. |
| --- | --- | --- |
| 1 | Website Link to lodge a complaint | https://www.sre.co.in/contact-us |
| 2 | Address, area of operation and telephone, email etc. | Address: - Cama building, 2nd & 3rd Floor, Dalal Street, Fort, Mumbai – 400 001. Tel:- 022 61937300 Email :- compliance@sre.co.in |


---

INTRODUCTION:

Customer service has great significance in the broking industry. The broking system in India

today has perhaps the largest outreach for delivery of investment services creating distinctive

customer experiences is essential to building brand loyalty and increasing the business volume.

To ensure a great customer experience, one of the most crucial resources for any company to

have is customer feedback.

Sykes & Ray Equities (I) Ltd (SREIL) has a Board approved Policy on Grievance Redressal

encapsulating key elements of complaint handling such as escalation levels, Turnaround Time

and review mechanism.

OBJECTIVE:

This SOP is being designed with a view to achieve the below objectives:

1. Formulating clear guidelines for definition of Query, Request & Complaint.

2. Appropriate review to improve effectiveness of Complaint handling and overall customer

service.

3. Improving Turnaround Time for Resolution.

4. Ensuring appropriate layers of Escalation.

5. Facilitating Root Cause Analysis to drive process improvement.

DEFINITION OF QUERY, REQUEST & COMPLAINT.

To further augment the definitions of Customer Service, the definitions of Query, Request and

complaint are defined for an enhanced understanding.


| Sl. | Category | Definition | Details |
| --- | --- | --- | --- |
| No |  |  |  |
| 1 | Query | Inquiry / clarification / action sought by a customer on products, features or service offered by the SREIL, which does not require any follow up or processing and can be resolved over the same Interaction. | Customer contacting any touch points to enquire about / seek clarification on any product/process/service offered by the SREIL including the status of a request before the expiry of the promised TAT. |


---


| 2 | Request | Transactions /service requests which require processing and have a specified turnaround time and are initiated based on customer requirement. Like request for data, contract note, statement, re- activation of account etc. | Customer requesting SREIL to process any request / activation of any services. At times, the front-end channel may not be able to fulfill the customer requirement in the same interaction or may require due diligence (maker- checker review mechanism), hence it will be logged into a system for fulfillment within the defined TAT. |
| --- | --- | --- | --- |
| 3 | Complaint | Customer raising a concern emanating from a failed transaction on account of deficiency in service, delay in fulfillment and / or non- conformance to stated arrangements with the customer. | Customer approaching any touch point on account of any request not closed/resolved within stipulated timeframe OR Resolution provided is incomplete/ inaccurate. |


Further customer disputes pertaining to delayornon-receiptof

securities / funds could be on account of delay at the clearing Corporation or at the Bank

through which the payment is being released which are beyond the control of SREIL,

Securitiesdebited / creditedinclient ’ s DPaccountonaccountof

Corporateaction , movementto IEPF , freezingofaccountsby

variousauthoritiesetc . whichare Beyondthecontrolof SREIL .

While SREIL will capture these interactions and will do its best for an appropriate

resolution, these issues are not on account of any failure or deficiency of service on part of

the SREIL.

---

HANDLING OF CUSTOMER COMPLAINTS

Branch/Authorised Person (AP) role and responsibilities:-

Acceptance of Complaints:

Complaints register should be made available to the customers in all branches and AP locations of

SREIL. Proper complaints register to be maintained and updated.

Complaints received through physical mode should be received and acknowledgment should

be provided. One copy of the acknowledgement should be preserved at the branch/AP office

for inspection purpose.

Complaint received through e-mail /letter/phone should be lodged in the Customer Complaint

& grievance redressal portal and should be attended on top priority along with complaints

assigned to the branch/AP from SREIL HO.

All complaints received at branch/AP level should be brought to the notice of HO immediately

i.e. within 24 hours of lodging by the client.

Any complaints which a re received from customer of SREIL about branch/AP should be

sharedwiththeconcernedbranch / APimmediatelyandalsoafeedback

andstatussoughtondailybasistill Itgetsresolved .

One Compliance executive should ensure that complaints portals like SEBI Scores, Smart

ODR and SREIL portal/Email ID is checked on daily basis for any complaints that are lodged

without giving scope for escalation.

Complaints which are outside the purview of complaints and vague shall be marked as Non-

Maintainable and same will be transferred to customer relation team to talk to client and

guide him and resolve his query.

Resolution of Complaints:

Once the complaint is received at branches, AP Office top priority should be given for redressing

the complaint with consultation of Head Office. Wherever HO intervention is required,

Branches/APs are requested to contact the concerned department at Head Office and get the

complaint resolved.

Once the complaint is resolved, draft reply has to be vetted at the senior level of the respective

department without fail, before communicating the same to the complainant with a copy to the

concerned respective branch/AP.

Branch /AP shall convey the complaint resolution to the customer and try to get the complaint

withdrawal/ resolution letter from the customer.

Handling Complaints received through SEBI Smart ODR and exchange portals.

One Compliance executive has to check on daily basis for any complaints that are lodged on

SEBI Scores, exchange Portals or on SREIL official email id i.e. compliance@sre.co.in or on

SREIL website.

After any complaint is lodged by any customer directly at SEBI portal or incase he is not

satisfied with our earlier reply, the same has to be brought to the notice of the compliance

officer immediately.

---

TURNAROUND TIME / ESCALATION MATRIX.

SREIL has defined a Turnaround time for resolution of each category which is duly recorded

in the system.


| Source of Compliant | Turnaround Time |
| --- | --- |
| Complaint received directly from Client about branch/AP or HO on SREIL Portal or official email ID. | To be replied within 15 days after sharing the complaint with concerned branch/AP or concerned department at HO. |
| Complaint received at branch/AP level | To be replied within 15 days after taking status of the same from branch/AP and asking them to resolve the same. |
| Complaint received through SEBI Scores Portal. | To be replied within time frame as may be required under the SEBI/Exchange rules, regulations, byelaws or circulars as may be defined from time to time by regulators. |


Staff Training and Guidance.

The members of the staff especially in Customer Relation department should be trained

and guided in handling clients complaints and that efforts should be made to resolve

client complaints at the earliest and to the best satisfaction of the client.

In case of General Complaints like non receipt of contract note, non receipt of funds,

securities etc which can be resolved immediately maximum TAT for resolving the

complaints should be 48 hours (2 working days) unless dependent on factors beyond the

control of SREIL.

SREIL has also a well-defined 3 level escalation matrix for resolving the customer

Complaints which is as under.


| Level of Complaint. | Level of Escalation | Concerned Person |
| --- | --- | --- |
| Level -1 | Head of Customer Relation | Ms. Ujwala Satam |
| Level -2 (Other than DP Related) | Compliance Officer/Director | Mr. Sidhant Prabhu |
| Level -2 (For DP Related) | Compliance Officer/Director | Mr. K K Varma |
| Level – 3 | CEO/Designated Director | Mr. Anup Gupta |


ROOT CAUSE ANALYSIS & DRIVING PROCESS IMPROVEMENTS

SREIL carries out a Root Cause Analysis and remediation of Complaints on a sample basis on

the Top Areas of Complaints. Any Process Improvements identified are also tracked for

effective implementation and sustainability and to reduce same nature of complaints.

End of Document.

---


"""

    mock_docs = [{
        "text":     SAMPLE_TEXT,
        "raw_text": SAMPLE_TEXT,
        "urls":     ["https://www.sre.co.in/contact-us"],
        "metadata": {"filename": "SOP.md", "format": "markdown"},
    }]

    extractor = KnowledgeExtractor()
    kb = extractor.build_knowledge_base(mock_docs)

    print("\n" + "=" * 60)
    print("KNOWLEDGE BASE SUMMARY")
    print("=" * 60)
    print(f"Abbreviations     : {list(kb['abbreviations'].items())[:5]}")
    print(f"Key Terms         : {kb['key_terms'][:8]}")
    print(f"Named Entities    : { {k: v for k, v in kb['named_entities'].items() if v} }")
    print(f"Definitions       : {kb['definitions'][:2]}")
    print(f"Tables            : {len(kb['tables'])} tables")
    print(f"Procedures        : {len(kb['procedures'])} blocks")
    print(f"TAT Rules         : {kb['tat_rules']}")
    print(f"Contact Info      : {kb['contact_info']}")
    print(f"\nCorpus sentences ({len(kb['corpus_sentences'])}):")
    for s in kb["corpus_sentences"][:10]:
        print(f"  • {s[:100]}")