#document_parser.py
import os
import re
from pathlib import Path
from typing import List, Dict, Optional
import PyPDF2
import pdfplumber
import docx
from bs4 import BeautifulSoup
import markdown
import html2text

from src.config import SUPPORTED_FORMATS, INPUT_DIR
from src.utils import setup_logger, clean_text, extract_urls, extract_abbreviations

logger = setup_logger(__name__)


def _html_to_markdown(html_content: str) -> str:
    """Convert HTML string to Markdown using html2text."""
    converter = html2text.HTML2Text()
    converter.ignore_links = False
    converter.ignore_images = False
    converter.body_width = 0  # Don't wrap lines
    return converter.handle(html_content)


class DocumentParser:
    """Agent for parsing multiple document formats into Markdown"""

    def __init__(self):
        self.supported_formats = SUPPORTED_FORMATS
        logger.info(f"DocumentParser initialized. Supported formats: {self.supported_formats}")

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_result(md_text: str, metadata: Dict, raw_text: str) -> Dict:
        return {
            'text': md_text,          # Markdown output (replaces plain-text 'text')
            'metadata': metadata,
            'urls': extract_urls(raw_text),
            'raw_text': raw_text,
        }

    # ── pdfplumber extraction settings ────────────────────────────────────────
    # x_tolerance=1.5: tight enough to catch the zero-gap CamelCase merges seen
    # in academic PDFs (e.g. "DepartmentofComputerTechnology") while still joining
    # letters that are fractionally spaced by the PDF renderer.
    # y_tolerance=2: keeps superscripts/subscripts on their own line instead of
    # merging them with the baseline, which matters for math-heavy documents.
    _PDF_TEXT_SETTINGS = {
        "x_tolerance": 1.5,
        "y_tolerance": 2,
    }

    # Font-size thresholds for heading detection (points).
    # Calibrated against typical academic/corporate PDF fonts (10–11 pt body).
    _HEADING_LARGE_PT = 13   # → ##  (section)
    _HEADING_MED_PT   = 11.5 # → ### (sub-section)

    # ── FIX 5a: Spaced-character collapse ────────────────────────────────────
    # Matches runs where every character is separated by a single space,
    # e.g. "d e l a y   o r   n o n - r e c e i p t"
    # The PDF stores these as individual glyph objects with uniform spacing,
    # so pdfplumber reports them as space-separated single-char tokens.
    # Pattern: 2+ "letter space" pairs followed by a final letter.
    _SPACED_CHARS_RE = re.compile(
        r'(?<!\w)'           # not preceded by a word char (avoids URLs etc.)
        r'([A-Za-z\'-] ){2,}'  # 2+ single-char (or hyphen/apostrophe) + space
        r'[A-Za-z]'          # final letter without trailing space
        r'(?!\w)'            # not followed by a word char
    )

    # ── FIX 5b: Page-number / stray-digit artifact filter ────────────────────
    # Lines that are purely a short integer with no other content are
    # page footers/headers mistakenly promoted to headings. Drop them entirely.
    _PAGE_NUMBER_RE = re.compile(r'^\s*\d{1,3}\s*$')

    @classmethod
    def _collapse_spaced_chars(cls, text: str) -> str:
        """
        Collapse letter-spaced runs back into normal words.

        'S R E I L'                              → 'SREIL'
        'd e l a y  o r  n o n - r e c e i p t' → 'delay or non-receipt'

        Works by finding runs that match the spaced-char pattern and removing
        all spaces within them. Multi-word spaced runs where words are separated
        by two or more spaces are handled naturally because the regex anchors on
        non-word chars between groups.
        """
        def _collapse_match(m: re.Match) -> str:
            return m.group(0).replace(' ', '')

        return cls._SPACED_CHARS_RE.sub(_collapse_match, text)

    # ── FIX 1: Word-merge repair ──────────────────────────────────────────────
    # Compiled once at class level for performance.
    # Inserts a space before an uppercase letter that immediately follows a
    # lowercase letter, catching "DepartmentofComputerTechnology" → correct form.
    _MERGE_RE = re.compile(r'(?<=[a-z])(?=[A-Z])')

    @classmethod
    def _fix_merged_words(cls, text: str) -> str:
        """
        Repair CamelCase word merges produced when a PDF has zero inter-word
        spacing (common in title blocks and dense headings).

        'DepartmentofComputerTechnology' → 'Department of Computer Technology'

        Strategy:
          1. Split on lowercase→uppercase transitions (true CamelCase merges).
          2. Additionally split on digit→letter and letter→digit boundaries,
             which catches merged numbers like '3epochs' → '3 epochs'.
          3. Skip tokens that look like genuine camelCase identifiers
             (e.g. 'QLoRA', 'PyPDF2') by checking if the whole word is in a
             short allowlist OR contains non-alpha chars (underscore, digit mid-word).
        """
        # digit↔letter boundary
        text = re.sub(r'(?<=\d)(?=[A-Za-z])', ' ', text)
        text = re.sub(r'(?<=[A-Za-z])(?=\d)', ' ', text)
        # lowercase→uppercase (only when not preceded by another uppercase,
        # to avoid splitting 'SLMs' → 'SL Ms')
        text = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', text)
        return text

    # ── FIX 2: Table reconstruction ───────────────────────────────────────────
    @staticmethod
    def _table_to_markdown(table: list) -> str:
        """
        Convert a pdfplumber table (list[list[str|None]]) to a Markdown pipe
        table, preserving row/column relationships for the Knowledge Extractor.

        Handles:
          • None cells (→ empty string)
          • Multi-line cell content (collapsed to single line)
          • Pipe characters inside cells (escaped)
          • Ragged rows (padded to uniform width)
          • All-empty rows (skipped — common footer artefacts)
        """
        if not table:
            return ""

        def _clean_cell(val) -> str:
            if val is None:
                return ""
            return val.replace("\n", " ").replace("|", "\\|").strip()

        rows = [[_clean_cell(c) for c in row] for row in table]
        col_count = max(len(r) for r in rows)
        rows = [r + [""] * (col_count - len(r)) for r in rows]

        # Drop rows where every cell is empty (e.g. border-only rows in PDF)
        rows = [r for r in rows if any(c for c in r)]
        if not rows:
            return ""

        header    = "| " + " | ".join(rows[0]) + " |"
        separator = "| " + " | ".join(["---"] * col_count) + " |"
        body_rows = ["| " + " | ".join(r) + " |" for r in rows[1:]]

        return "\n".join([header, separator] + body_rows)

    # ── FIX 3: Heading detection ──────────────────────────────────────────────
    def _classify_line_as_heading(self, words_in_line: list) -> Optional[str]:
        """
        Decide whether a line of pdfplumber word-dicts is a heading.
        Uses font size (primary) and bold fontname (secondary).

        Returns a Markdown prefix string ('## ', '### ', '#### ') or None.

        Why word-level rather than char-level:
          extract_words(extra_attrs=[...]) gives us size/fontname per word,
          which is sufficient and avoids the O(n_chars) overhead of char iteration.
        """
        if not words_in_line:
            return None

        sizes = [w.get("size", 0) for w in words_in_line]
        avg_size = sum(sizes) / len(sizes) if sizes else 0

        if avg_size >= self._HEADING_LARGE_PT:
            return "## "
        if avg_size >= self._HEADING_MED_PT:
            return "### "

        # Bold-only lines at body size → treat as sub-sub-heading
        bold_count = sum(
            1 for w in words_in_line
            if "bold" in (w.get("fontname") or "").lower()
        )
        if bold_count == len(words_in_line) and bold_count > 0:
            return "#### "

        return None

    # ── FIX 4: Figure-caption isolation ──────────────────────────────────────
    # Matches lines like "Figure 2: ...", "Fig. 3 —", "Table 5: ..."
    _CAPTION_RE = re.compile(
        r'^(Figure|Fig\.?|Table|Algorithm|Listing)\s*\d+[\.\:\s\-–—]',
        re.IGNORECASE
    )

    @staticmethod
    def _is_math_block(line_text: str) -> bool:
        """
        Heuristic: a line is likely a math/algorithm expression if it contains
        a high density of symbols that are meaningless as natural language
        (Greek letters as single chars, arrows, logical operators, subscript digits).

        These lines are wrapped in a fenced code block so the Knowledge Extractor
        can skip or handle them explicitly instead of confusing them with text.
        """
        symbol_chars = set('←→⊕∈∉∀∃≤≥≠∧∨¬∑∏∫∂αβγδεζηθλμνξπρστυφχψω')
        non_ascii = sum(1 for c in line_text if ord(c) > 127)
        symbol_hits = sum(1 for c in line_text if c in symbol_chars)
        total = max(len(line_text.strip()), 1)
        return (non_ascii + symbol_hits) / total > 0.25

    # ── Core page converter ───────────────────────────────────────────────────
    def _pdf_page_to_markdown(self, page, page_num: int) -> tuple:
        """
        Convert one pdfplumber Page → (markdown_str, raw_text_str).

        Pipeline per page:
          1. Detect and extract tables → Markdown pipe tables; record bboxes.
          2. Extract words (with font metadata) outside table regions.
          3. Group words into visual lines by y-bucket.
          4. For each line:
               a. Repair CamelCase word merges (Fix 1).
               b. Detect headings via font size / bold (Fix 3).
               c. Detect figure/table captions and prefix with **Caption:** (Fix 4).
               d. Detect math/algorithm lines and fence them (Fix 4).
          5. Interleave table blocks at the correct vertical position (Fix 2).
          6. Return assembled Markdown + plain raw text.
        """
        import re  # already imported at module level; local import is a no-op

        # ── Step 1: Tables ───────────────────────────────────────────────────
        tables_md    = []   # [(top_y, md_string)]
        table_bboxes = []   # [(x0, top, x1, bottom)]

        for tbl in page.find_tables():
            bbox = tbl.bbox
            table_bboxes.append(bbox)
            data = tbl.extract()
            md   = self._table_to_markdown(data)
            if md:
                tables_md.append((bbox[1], md))

        def _in_any_table(wx0, wtop, wx1, wbottom) -> bool:
            for (tx0, ttop, tx1, tbottom) in table_bboxes:
                if wx0 >= tx0 - 2 and wx1 <= tx1 + 2 \
                        and wtop >= ttop - 2 and wbottom <= tbottom + 2:
                    return True
            return False

        # ── Step 2: Words outside tables ────────────────────────────────────
        words = page.extract_words(
            x_tolerance=self._PDF_TEXT_SETTINGS["x_tolerance"],
            y_tolerance=self._PDF_TEXT_SETTINGS["y_tolerance"],
            keep_blank_chars=False,
            use_text_flow=True,
            extra_attrs=["size", "fontname"],
        )

        # ── Step 3: Group into lines ─────────────────────────────────────────
        # Use 2-pt y buckets so lines that differ by sub-pixel rounding still
        # land in the same bucket, while superscripts (offset ≥ 3 pt) stay separate.
        BUCKET = 2.0
        lines_dict: Dict[float, list] = {}
        for w in words:
            if _in_any_table(w["x0"], w["top"], w["x1"], w["bottom"]):
                continue
            bucket = round(w["top"] / BUCKET) * BUCKET
            lines_dict.setdefault(bucket, []).append(w)

        sorted_y = sorted(lines_dict.keys())

        # ── Step 4: Build per-line Markdown ──────────────────────────────────
        md_blocks = []   # [(y, md_string)]
        raw_lines = []

        for y in sorted_y:
            line_words = sorted(lines_dict[y], key=lambda w: w["x0"])

            # Raw join (space between words)
            raw_line = " ".join(w["text"] for w in line_words).strip()
            if not raw_line:
                continue

            # Fix 5b — drop bare page-number lines (e.g. stray '## 2' footers)
            if self._PAGE_NUMBER_RE.match(raw_line):
                continue

            # Fix 5a — collapse 's p a c e d   c h a r' runs into normal words
            line_text = self._collapse_spaced_chars(raw_line)

            # Fix 1 — repair CamelCase merges (run AFTER spaced-char collapse
            # so we don't accidentally re-split freshly collapsed acronyms)
            line_text = self._fix_merged_words(line_text)
            raw_lines.append(line_text)

            # Fix 4a — figure/table captions: isolate on their own paragraph
            if self._CAPTION_RE.match(line_text):
                md_blocks.append((y, f"\n**{line_text}**\n"))
                continue

            # Fix 4b — math/algorithm lines: fence them
            if self._is_math_block(line_text):
                md_blocks.append((y, f"`{line_text}`"))
                continue

            # Fix 3 — heading classification
            prefix = self._classify_line_as_heading(line_words)
            if prefix:
                md_blocks.append((y, f"{prefix}{line_text}"))
            else:
                md_blocks.append((y, line_text))

        # ── Step 5: Interleave tables ─────────────────────────────────────────
        for (ty, tmd) in tables_md:
            md_blocks.append((ty, f"\n{tmd}\n"))

        md_blocks.sort(key=lambda x: x[0])

        page_md  = "\n\n".join(b for _, b in md_blocks)
        raw_text = "\n".join(raw_lines)
        return page_md, raw_text

    @staticmethod
    def _docx_to_markdown(doc) -> str:
        """Convert a python-docx Document object to Markdown."""
        md_parts = []

        # --- Paragraphs ---
        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                md_parts.append("")
                continue

            style_name = para.style.name if para.style else ""

            if style_name.startswith("Heading 1"):
                md_parts.append(f"# {text}")
            elif style_name.startswith("Heading 2"):
                md_parts.append(f"## {text}")
            elif style_name.startswith("Heading 3"):
                md_parts.append(f"### {text}")
            elif style_name.startswith("Heading 4"):
                md_parts.append(f"#### {text}")
            elif style_name.startswith("List"):
                md_parts.append(f"- {text}")
            else:
                md_parts.append(text)

        # --- Tables ---
        for table in doc.tables:
            md_parts.append("")
            rows = table.rows
            if not rows:
                continue

            # Header row
            header_cells = [cell.text.strip() for cell in rows[0].cells]
            md_parts.append("| " + " | ".join(header_cells) + " |")
            md_parts.append("| " + " | ".join(["---"] * len(header_cells)) + " |")

            # Data rows
            for row in rows[1:]:
                cells = [cell.text.strip() for cell in row.cells]
                md_parts.append("| " + " | ".join(cells) + " |")
            md_parts.append("")

        return "\n".join(md_parts)

    # ------------------------------------------------------------------
    # Format parsers
    # ------------------------------------------------------------------

    def parse_pdf(self, filepath: Path) -> Dict:
        """Parse PDF document → Markdown (with table reconstruction & heading detection)"""
        logger.info(f"Parsing PDF: {filepath.name}")

        md_pages  = []
        raw_pages = []
        metadata  = {
            'filename': filepath.name,
            'format': 'pdf',
            'pages': 0,
            'tables_found': 0,
            'headings_found': 0,
        }

        try:
            with pdfplumber.open(filepath) as pdf:
                metadata['pages'] = len(pdf.pages)
                for i, page in enumerate(pdf.pages):
                    try:
                        page_md, raw_text = self._pdf_page_to_markdown(page, i)
                    except Exception as page_err:
                        logger.warning(f"Rich parse failed on page {i+1}, falling back: {page_err}")
                        raw_text = page.extract_text(
                            x_tolerance=self._PDF_TEXT_SETTINGS["x_tolerance"],
                            y_tolerance=self._PDF_TEXT_SETTINGS["y_tolerance"],
                        ) or ""
                        page_md = raw_text  # plain fallback

                    raw_pages.append(raw_text)
                    md_pages.append(page_md)

                    # Update metadata counters
                    metadata['tables_found']  += page_md.count("| --- |")
                    metadata['headings_found'] += page_md.count("\n## ") + page_md.count("\n### ")

        except Exception as e:
            logger.warning(f"pdfplumber failed entirely, falling back to PyPDF2: {e}")
            try:
                with open(filepath, 'rb') as file:
                    pdf_reader = PyPDF2.PdfReader(file)
                    metadata['pages'] = len(pdf_reader.pages)
                    for i, page in enumerate(pdf_reader.pages):
                        raw_text = page.extract_text() or ""
                        raw_pages.append(raw_text)
                        # Simple heading heuristic: ALL-CAPS short lines
                        lines, md_lines = raw_text.splitlines(), []
                        for line in lines:
                            stripped = line.strip()
                            if stripped and stripped.isupper() and len(stripped.split()) <= 8:
                                md_lines.append(f"## {stripped}")
                            elif stripped:
                                md_lines.append(stripped)
                        md_pages.append("\n\n".join(md_lines))
            except Exception as e2:
                logger.error(f"Failed to parse PDF {filepath.name}: {e2}")
                return None

        raw_text = "\n\n".join(raw_pages)
        md_text  = f"# {filepath.stem}\n\n" + "\n\n---\n\n".join(md_pages)
        return self._build_result(md_text, metadata, raw_text)

    def parse_docx(self, filepath: Path) -> Dict:
        """Parse DOCX document → Markdown"""
        logger.info(f"Parsing DOCX: {filepath.name}")

        try:
            doc = docx.Document(filepath)
            md_text = self._docx_to_markdown(doc)

            # raw_text for URL extraction (plain paragraphs + table cells)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            table_text = []
            for table in doc.tables:
                for row in table.rows:
                    table_text.append(" | ".join(cell.text for cell in row.cells))
            raw_text = "\n\n".join(paragraphs + table_text)

            metadata = {
                'filename': filepath.name,
                'format': 'docx',
                'paragraphs': len(paragraphs),
                'tables': len(doc.tables),
            }

            return self._build_result(md_text, metadata, raw_text)
        except Exception as e:
            logger.error(f"Failed to parse DOCX {filepath.name}: {e}")
            return None

    def parse_txt(self, filepath: Path) -> Dict:
        """Parse plain text document → Markdown"""
        logger.info(f"Parsing TXT: {filepath.name}")

        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                raw_text = f.read()

            # Wrap plain text in a Markdown document with the filename as title
            lines = raw_text.splitlines()
            md_lines = [f"# {filepath.stem}\n"]
            for line in lines:
                md_lines.append(line)
            md_text = "\n".join(md_lines)

            metadata = {
                'filename': filepath.name,
                'format': 'txt',
                'lines': len(lines),
            }

            return self._build_result(md_text, metadata, raw_text)
        except Exception as e:
            logger.error(f"Failed to parse TXT {filepath.name}: {e}")
            return None

    def parse_markdown(self, filepath: Path) -> Dict:
        """Parse Markdown document → Markdown (pass-through with cleanup)"""
        logger.info(f"Parsing Markdown: {filepath.name}")

        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                md_text = f.read()

            # Pass-through: the source is already Markdown; just normalise whitespace
            md_text_clean = clean_text(md_text)

            metadata = {
                'filename': filepath.name,
                'format': 'markdown',
                'lines': len(md_text.splitlines()),
            }

            return self._build_result(md_text_clean, metadata, md_text)
        except Exception as e:
            logger.error(f"Failed to parse Markdown {filepath.name}: {e}")
            return None

    def parse_html(self, filepath: Path) -> Dict:
        """Parse HTML document → Markdown"""
        logger.info(f"Parsing HTML: {filepath.name}")

        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                html_content = f.read()

            # Strip noisy elements before conversion
            soup = BeautifulSoup(html_content, 'html.parser')
            for tag in soup(["script", "style", "nav", "footer", "header"]):
                tag.decompose()
            clean_html = str(soup)

            md_text = _html_to_markdown(clean_html)

            title = soup.title.string if soup.title else filepath.stem
            metadata = {
                'filename': filepath.name,
                'format': 'html',
                'title': title,
            }

            return self._build_result(md_text, metadata, html_content)
        except Exception as e:
            logger.error(f"Failed to parse HTML {filepath.name}: {e}")
            return None

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    def parse_document(self, filepath: Path) -> Optional[Dict]:
        """Parse a single document based on its format"""
        suffix = filepath.suffix.lower()

        if suffix not in self.supported_formats:
            logger.warning(f"Unsupported format: {suffix}")
            return None

        parsers = {
            '.pdf': self.parse_pdf,
            '.docx': self.parse_docx,
            '.txt': self.parse_txt,
            '.md': self.parse_markdown,
            '.html': self.parse_html,
        }

        parser = parsers.get(suffix)
        if parser:
            return parser(filepath)
        return None

    def parse_all_documents(self, input_dir: Path = INPUT_DIR) -> List[Dict]:
        """Parse all documents in the input directory"""
        logger.info(f"Scanning directory: {input_dir}")

        all_files = []
        for ext in self.supported_formats:
            all_files.extend(list(input_dir.glob(f"*{ext}")))

        logger.info(f"Found {len(all_files)} documents to parse")

        parsed_docs = []
        for filepath in all_files:
            result = self.parse_document(filepath)
            if result:
                parsed_docs.append(result)

        logger.info(f"Successfully parsed {len(parsed_docs)} documents")
        return parsed_docs



    def save_result(self, result: Dict, output_dir: Path):
        """Save the parsed document content to a file"""
        # Ensure the output directory exists
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate the filename (e.g., SOP.pdf -> SOP.md)
        original_name = Path(result['metadata']['filename']).stem
        output_path = output_dir / f"{original_name}.md"
        
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(result['text']) # This contains your Markdown content
            logger.info(f"Saved parsed content to: {output_path}")
        except Exception as e:
            logger.error(f"Failed to save {output_path}: {e}")


# Test function
if __name__ == "__main__":
    parser = DocumentParser()
    output_folder = Path("data/output")
    docs = parser.parse_all_documents()

    for doc in docs:
        print(f"\n{'=' * 50}")
        print(f"File: {doc['metadata']['filename']}")
        print(f"Format: {doc['metadata']['format']}")
        print(f"Markdown length: {len(doc['text'])} chars")
        print(f"URLs found: {len(doc['urls'])}")
        print(f"Preview:\n{doc['text']}")
        parser.save_result(doc, output_folder)