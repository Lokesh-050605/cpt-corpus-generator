# document_parser.py
"""
Stage 1 — Document Parser
Converts PDF / DOCX / TXT / HTML / MD → clean Markdown.
Scanned pages are automatically OCR'd via pytesseract (with EasyOCR fallback).
"""

import os
import re
import io
import base64
from pathlib import Path
from typing import List, Dict, Optional, Tuple

import PyPDF2
import pdfplumber
import docx
from bs4 import BeautifulSoup
import html2text
import markdown

# ── OCR imports (graceful degradation) ───────────────────────────────────────
try:
    import pytesseract
    from PIL import Image
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

try:
    import easyocr
    EASYOCR_AVAILABLE = True
    _easyocr_reader = None          # lazy singleton
except ImportError:
    EASYOCR_AVAILABLE = False

try:
    import fitz  # PyMuPDF — best for rasterising PDF pages for OCR
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

from src.config import SUPPORTED_FORMATS, INPUT_DIR
from src.utils import setup_logger, clean_text, extract_urls

logger = setup_logger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _html_to_markdown(html_content: str) -> str:
    converter = html2text.HTML2Text()
    converter.ignore_links = False
    converter.ignore_images = False
    converter.body_width = 0
    return converter.handle(html_content)


def _get_easyocr_reader():
    global _easyocr_reader
    if _easyocr_reader is None:
        _easyocr_reader = easyocr.Reader(['en'], gpu=False, verbose=False)
    return _easyocr_reader


def _ocr_image(pil_image) -> str:
    """
    Run OCR on a PIL Image.  Tries Tesseract first, then EasyOCR, then returns ''.
    """
    if TESSERACT_AVAILABLE:
        try:
            text = pytesseract.image_to_string(pil_image, config='--oem 3 --psm 6')
            if text.strip():
                return text
        except Exception as e:
            logger.debug(f"Tesseract OCR error: {e}")

    if EASYOCR_AVAILABLE:
        try:
            import numpy as np
            reader = _get_easyocr_reader()
            result = reader.readtext(np.array(pil_image), detail=0, paragraph=True)
            text = "\n".join(result)
            if text.strip():
                return text
        except Exception as e:
            logger.debug(f"EasyOCR error: {e}")

    logger.warning("No OCR engine available — returning empty string for image page.")
    return ""


def _rasterise_page_pymupdf(pdf_path: Path, page_index: int, dpi: int = 200):
    """Return a PIL Image of a PDF page using PyMuPDF."""
    doc = fitz.open(str(pdf_path))
    page = doc.load_page(page_index)
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    doc.close()
    return img


def _is_scanned_page(page_text: str, min_chars: int = 30) -> bool:
    """Heuristic: if pdfplumber extracts fewer than min_chars, treat as scanned."""
    return len(page_text.strip()) < min_chars


# ─────────────────────────────────────────────────────────────────────────────
# DocumentParser
# ─────────────────────────────────────────────────────────────────────────────

class DocumentParser:
    """
    Converts documents of various formats into clean Markdown strings.

    Output schema per document
    --------------------------
    {
        'filename': str,
        'format':   str,           # 'pdf' | 'docx' | 'txt' | 'md' | 'html'
        'markdown': str,           # ← primary output consumed by MarkdownAnalyzer
        'raw_text': str,           # plain text (for URL / abbreviation extraction)
        'urls':     List[str],
        'metadata': Dict,          # page count, table count, ocr_pages, …
        'ocr_used': bool,
    }
    """

    # ── PDF extraction settings ───────────────────────────────────────────────
    _PDF_TEXT_SETTINGS = {"x_tolerance": 1.5, "y_tolerance": 2}
    _HEADING_LARGE_PT  = 13
    _HEADING_MED_PT    = 11.5
    _SPACED_CHARS_RE   = re.compile(
        r'(?<!\w)([A-Za-z\'-] ){2,}[A-Za-z](?!\w)'
    )
    _PAGE_NUMBER_RE    = re.compile(r'^\s*\d{1,3}\s*$')
    _CAPTION_RE        = re.compile(
        r'^(Figure|Fig\.?|Table|Algorithm|Listing)\s*\d+[\.\:\s\-–—]',
        re.IGNORECASE,
    )

    def __init__(self, ocr_dpi: int = 200, ocr_lang: str = "en"):
        self.supported_formats = SUPPORTED_FORMATS
        self.ocr_dpi = ocr_dpi
        ocr_status = (
            "tesseract" if TESSERACT_AVAILABLE
            else "easyocr" if EASYOCR_AVAILABLE
            else "NONE"
        )
        logger.info(f"DocumentParser ready | OCR engine: {ocr_status}")

    # ── Internal utilities ────────────────────────────────────────────────────

    @classmethod
    def _collapse_spaced_chars(cls, text: str) -> str:
        return cls._SPACED_CHARS_RE.sub(lambda m: m.group(0).replace(" ", ""), text)

    @staticmethod
    def _fix_merged_words(text: str) -> str:
        text = re.sub(r'(?<=\d)(?=[A-Za-z])', ' ', text)
        text = re.sub(r'(?<=[A-Za-z])(?=\d)', ' ', text)
        text = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', text)
        return text

    @staticmethod
    def _table_to_markdown(table: list) -> str:
        if not table:
            return ""

        def _cell(v) -> str:
            return (v or "").replace("\n", " ").replace("|", "\\|").strip()

        rows = [[_cell(c) for c in row] for row in table]
        col_count = max(len(r) for r in rows)
        rows = [r + [""] * (col_count - len(r)) for r in rows]
        rows = [r for r in rows if any(r)]
        if not rows:
            return ""

        hdr = "| " + " | ".join(rows[0]) + " |"
        sep = "| " + " | ".join(["---"] * col_count) + " |"
        body = ["| " + " | ".join(r) + " |" for r in rows[1:]]
        return "\n".join([hdr, sep] + body)

    def _classify_heading(self, words_in_line: list) -> Optional[str]:
        if not words_in_line:
            return None
        sizes = [w.get("size", 0) for w in words_in_line]
        avg = sum(sizes) / len(sizes)
        if avg >= self._HEADING_LARGE_PT:
            return "## "
        if avg >= self._HEADING_MED_PT:
            return "### "
        bold = sum(1 for w in words_in_line if "bold" in (w.get("fontname") or "").lower())
        if bold == len(words_in_line) and bold > 0:
            return "#### "
        return None

    @staticmethod
    def _is_math_block(line: str) -> bool:
        symbols = set('←→⊕∈∉∀∃≤≥≠∧∨¬∑∏∫∂αβγδεζηθλμνξπρστυφχψω')
        non_ascii = sum(1 for c in line if ord(c) > 127)
        hits = sum(1 for c in line if c in symbols)
        total = max(len(line.strip()), 1)
        return (non_ascii + hits) / total > 0.25

    # ── PDF page → Markdown ───────────────────────────────────────────────────

    def _pdf_page_to_markdown(self, page, page_num: int) -> Tuple[str, str]:
        """Convert one pdfplumber Page to (markdown, raw_text)."""
        # Step 1 — tables
        tables_md, table_bboxes = [], []
        for tbl in page.find_tables():
            bbox = tbl.bbox
            table_bboxes.append(bbox)
            md = self._table_to_markdown(tbl.extract())
            if md:
                tables_md.append((bbox[1], md))

        def _in_table(wx0, wtop, wx1, wbot):
            for (tx0, tt, tx1, tb) in table_bboxes:
                if wx0 >= tx0 - 2 and wx1 <= tx1 + 2 and wtop >= tt - 2 and wbot <= tb + 2:
                    return True
            return False

        # Step 2 — words outside tables
        words = page.extract_words(
            x_tolerance=self._PDF_TEXT_SETTINGS["x_tolerance"],
            y_tolerance=self._PDF_TEXT_SETTINGS["y_tolerance"],
            keep_blank_chars=False,
            use_text_flow=True,
            extra_attrs=["size", "fontname"],
        )

        # Step 3 — group into visual lines
        BUCKET = 2.0
        lines_dict: Dict[float, list] = {}
        for w in words:
            if _in_table(w["x0"], w["top"], w["x1"], w["bottom"]):
                continue
            bucket = round(w["top"] / BUCKET) * BUCKET
            lines_dict.setdefault(bucket, []).append(w)

        # Step 4 — per-line Markdown
        md_blocks, raw_lines = [], []
        for y in sorted(lines_dict):
            line_words = sorted(lines_dict[y], key=lambda w: w["x0"])
            raw_line = " ".join(w["text"] for w in line_words).strip()
            if not raw_line or self._PAGE_NUMBER_RE.match(raw_line):
                continue
            line_text = self._fix_merged_words(self._collapse_spaced_chars(raw_line))
            raw_lines.append(line_text)

            if self._CAPTION_RE.match(line_text):
                md_blocks.append((y, f"\n**{line_text}**\n"))
            elif self._is_math_block(line_text):
                md_blocks.append((y, f"`{line_text}`"))
            else:
                prefix = self._classify_heading(line_words)
                md_blocks.append((y, f"{prefix}{line_text}" if prefix else line_text))

        # Step 5 — interleave tables
        for (ty, tmd) in tables_md:
            md_blocks.append((ty, f"\n{tmd}\n"))
        md_blocks.sort(key=lambda x: x[0])

        return "\n\n".join(b for _, b in md_blocks), "\n".join(raw_lines)

    # ── Format parsers ────────────────────────────────────────────────────────

    def parse_pdf(self, filepath: Path) -> Optional[Dict]:
        logger.info(f"Parsing PDF: {filepath.name}")
        md_pages, raw_pages = [], []
        meta = {
            "filename": filepath.name,
            "format": "pdf",
            "pages": 0,
            "tables_found": 0,
            "headings_found": 0,
            "ocr_pages": 0,
        }
        ocr_used = False

        try:
            with pdfplumber.open(filepath) as pdf:
                meta["pages"] = len(pdf.pages)
                for i, page in enumerate(pdf.pages):
                    try:
                        page_md, raw_text = self._pdf_page_to_markdown(page, i)
                    except Exception as e:
                        logger.warning(f"Rich parse failed p{i+1}: {e}")
                        raw_text = page.extract_text(
                            x_tolerance=self._PDF_TEXT_SETTINGS["x_tolerance"],
                            y_tolerance=self._PDF_TEXT_SETTINGS["y_tolerance"],
                        ) or ""
                        page_md = raw_text

                    # ── OCR fallback for scanned pages ────────────────────────
                    if _is_scanned_page(raw_text):
                        logger.info(f"  Page {i+1} appears scanned — running OCR…")
                        ocr_used = True
                        meta["ocr_pages"] += 1
                        try:
                            if PYMUPDF_AVAILABLE:
                                pil_img = _rasterise_page_pymupdf(filepath, i, self.ocr_dpi)
                            else:
                                # Fallback: use pdfplumber's page image
                                pil_img = page.to_image(resolution=self.ocr_dpi).original
                            ocr_text = _ocr_image(pil_img)
                            if ocr_text.strip():
                                raw_text = ocr_text
                                page_md = ocr_text   # plain OCR text as Markdown
                        except Exception as ocr_err:
                            logger.warning(f"  OCR failed for page {i+1}: {ocr_err}")

                    raw_pages.append(raw_text)
                    md_pages.append(page_md)
                    meta["tables_found"]  += page_md.count("| --- |")
                    meta["headings_found"] += page_md.count("\n## ") + page_md.count("\n### ")

        except Exception as e:
            logger.warning(f"pdfplumber failed, trying PyPDF2: {e}")
            try:
                with open(filepath, "rb") as f:
                    reader = PyPDF2.PdfReader(f)
                    meta["pages"] = len(reader.pages)
                    for i, page in enumerate(reader.pages):
                        raw_text = page.extract_text() or ""
                        # OCR if empty
                        if _is_scanned_page(raw_text) and PYMUPDF_AVAILABLE:
                            logger.info(f"  OCR on page {i+1} via PyMuPDF…")
                            ocr_used = True
                            meta["ocr_pages"] += 1
                            try:
                                pil_img = _rasterise_page_pymupdf(filepath, i, self.ocr_dpi)
                                raw_text = _ocr_image(pil_img) or raw_text
                            except Exception as ocr_err:
                                logger.warning(f"OCR failed: {ocr_err}")
                        raw_pages.append(raw_text)
                        lines = raw_text.splitlines()
                        md_lines = []
                        for line in lines:
                            s = line.strip()
                            if s and s.isupper() and len(s.split()) <= 8:
                                md_lines.append(f"## {s}")
                            elif s:
                                md_lines.append(s)
                        md_pages.append("\n\n".join(md_lines))
            except Exception as e2:
                logger.error(f"Failed to parse PDF {filepath.name}: {e2}")
                return None

        raw_text = "\n\n".join(raw_pages)
        md_text  = f"# {filepath.stem}\n\n" + "\n\n---\n\n".join(md_pages)
        meta["ocr_used"] = ocr_used
        return self._build_result(md_text, raw_text, meta, ocr_used)

    def parse_docx(self, filepath: Path) -> Optional[Dict]:
        logger.info(f"Parsing DOCX: {filepath.name}")
        try:
            doc = docx.Document(filepath)

            md_parts = []
            for para in doc.paragraphs:
                text = para.text.strip()
                if not text:
                    md_parts.append("")
                    continue
                sname = para.style.name if para.style else ""
                if sname.startswith("Heading 1"):   md_parts.append(f"# {text}")
                elif sname.startswith("Heading 2"): md_parts.append(f"## {text}")
                elif sname.startswith("Heading 3"): md_parts.append(f"### {text}")
                elif sname.startswith("Heading 4"): md_parts.append(f"#### {text}")
                elif sname.startswith("List"):       md_parts.append(f"- {text}")
                else:                                md_parts.append(text)

            for table in doc.tables:
                md_parts.append("")
                if not table.rows:
                    continue
                hdrs = [c.text.strip() for c in table.rows[0].cells]
                md_parts.append("| " + " | ".join(hdrs) + " |")
                md_parts.append("| " + " | ".join(["---"] * len(hdrs)) + " |")
                for row in table.rows[1:]:
                    md_parts.append("| " + " | ".join(c.text.strip() for c in row.cells) + " |")
                md_parts.append("")

            md_text  = "\n".join(md_parts)
            raw_text = "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
            meta = {
                "filename": filepath.name,
                "format": "docx",
                "paragraphs": len(doc.paragraphs),
                "tables": len(doc.tables),
            }
            return self._build_result(md_text, raw_text, meta, False)
        except Exception as e:
            logger.error(f"Failed DOCX {filepath.name}: {e}")
            return None

    def parse_txt(self, filepath: Path) -> Optional[Dict]:
        logger.info(f"Parsing TXT: {filepath.name}")
        try:
            raw_text = filepath.read_text(encoding="utf-8", errors="ignore")
            md_text  = f"# {filepath.stem}\n\n{raw_text}"
            meta = {"filename": filepath.name, "format": "txt", "lines": raw_text.count("\n")}
            return self._build_result(md_text, raw_text, meta, False)
        except Exception as e:
            logger.error(f"Failed TXT {filepath.name}: {e}")
            return None

    def parse_markdown(self, filepath: Path) -> Optional[Dict]:
        logger.info(f"Parsing MD: {filepath.name}")
        try:
            raw_text = filepath.read_text(encoding="utf-8", errors="ignore")
            meta = {"filename": filepath.name, "format": "markdown", "lines": raw_text.count("\n")}
            return self._build_result(raw_text, raw_text, meta, False)
        except Exception as e:
            logger.error(f"Failed MD {filepath.name}: {e}")
            return None

    def parse_html(self, filepath: Path) -> Optional[Dict]:
        logger.info(f"Parsing HTML: {filepath.name}")
        try:
            html_content = filepath.read_text(encoding="utf-8", errors="ignore")
            soup = BeautifulSoup(html_content, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header"]):
                tag.decompose()
            md_text = _html_to_markdown(str(soup))
            title   = soup.title.string if soup.title else filepath.stem
            meta    = {"filename": filepath.name, "format": "html", "title": title}
            return self._build_result(md_text, html_content, meta, False)
        except Exception as e:
            logger.error(f"Failed HTML {filepath.name}: {e}")
            return None

    # ── Result builder ────────────────────────────────────────────────────────

    @staticmethod
    def _build_result(md_text: str, raw_text: str, metadata: Dict, ocr_used: bool) -> Dict:
        return {
            "markdown": md_text,
            "raw_text": raw_text,
            "urls": extract_urls(raw_text),
            "metadata": metadata,
            "ocr_used": ocr_used,
            "filename": metadata.get("filename", ""),
            "format": metadata.get("format", ""),
        }

    # ── Dispatch ──────────────────────────────────────────────────────────────

    def parse_document(self, filepath: Path) -> Optional[Dict]:
        suffix = filepath.suffix.lower()
        if suffix not in self.supported_formats:
            logger.warning(f"Unsupported format: {suffix}")
            return None
        parsers = {
            ".pdf":  self.parse_pdf,
            ".docx": self.parse_docx,
            ".txt":  self.parse_txt,
            ".md":   self.parse_markdown,
            ".html": self.parse_html,
        }
        parser = parsers.get(suffix)
        return parser(filepath) if parser else None

    def parse_all_documents(self, input_dir: Path = INPUT_DIR) -> List[Dict]:
        logger.info(f"Scanning: {input_dir}")
        all_files = []
        for ext in self.supported_formats:
            all_files.extend(input_dir.glob(f"*{ext}"))

        logger.info(f"Found {len(all_files)} documents")
        results = []
        for fp in all_files:
            doc = self.parse_document(fp)
            if doc:
                results.append(doc)
        logger.info(f"Parsed {len(results)} documents successfully")
        return results

    def save_markdown(self, doc: Dict, output_dir: Path):
        output_dir.mkdir(parents=True, exist_ok=True)
        stem = Path(doc["metadata"]["filename"]).stem
        out  = output_dir / f"{stem}.md"
        out.write_text(doc["markdown"], encoding="utf-8")
        logger.info(f"Saved markdown: {out}")
