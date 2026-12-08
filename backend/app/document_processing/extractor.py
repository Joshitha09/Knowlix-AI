"""
Knowlix AI — Document text extractor
Supports: PDF, DOCX, TXT, MD, CSV, XLS, XLSX

Key design decisions for tabular data (Excel/CSV):
  - Every row is extracted as a self-contained text unit that includes ALL
    column headers so roll numbers / IDs stay bound to their values.
  - Row text format:  "ColA: val | ColB: val | ColC: val"
  - Rows are grouped into small pages (~25 rows each) so the chunker keeps
    complete rows together and never splits a row across chunks.
  - Roll numbers / student IDs are normalised (stripped, uppercased) during
    extraction so downstream exact-match search works reliably.
"""

import os
import re
import logging
from typing import List

logger = logging.getLogger("knowlix.extractor")


class DocumentContent:
    def __init__(self, text: str, page_number: int = 1):
        self.text = text
        self.page_number = page_number


# ─── Text cleaning (PDF / DOCX / TXT) ────────────────────────────────────────

def _clean_text(text: str) -> str:
    """Fix common PDF/DOCX artefacts."""
    text = re.sub(r'(\w)-\n(\w)', r'\1\2', text)          # rejoin hyphenated words
    text = re.sub(r'(?m)^.*?\d+\s*/\s*\d+\s*$', '', text) # strip slide footers
    text = re.sub(r'(?m)^\s*\d+\s*/\s*\d+\s*$', '', text) # strip "3 / 13"
    text = re.sub(r'(?m)^\s*Page\s+\d+\s*$', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\n{3,}', '\n\n', text)
    lines = [l.rstrip() for l in text.splitlines()]
    return '\n'.join(lines).strip()


# ─── Normalise a cell value to string ────────────────────────────────────────

def _cell_str(val) -> str:
    """Convert any Excel cell value to a clean string."""
    if val is None:
        return ""
    # Numeric cells (float/int) — strip .0 for integers
    if isinstance(val, float):
        return str(int(val)) if val == int(val) else str(val)
    if isinstance(val, int):
        return str(val)
    return str(val).strip()


def _norm_id(val: str) -> str:
    """Normalise an ID / roll number: strip, uppercase."""
    return val.strip().upper()


# ─── Excel / CSV row → text ───────────────────────────────────────────────────

def _rows_to_pages(
    headers: List[str],
    rows: List[List[str]],
    rows_per_page: int = 25,
) -> List[DocumentContent]:
    """
    Convert a list of row-value-lists into DocumentContent pages.
    Each row becomes:  "Header1: val1 | Header2: val2 | ..."
    Rows are grouped into pages of `rows_per_page` so chunking is efficient.
    """
    pages: List[DocumentContent] = []
    page_num = 1
    buffer: List[str] = []

    for row_vals in rows:
        # Build "Header: value" pairs, skip columns where both header and val are empty
        pairs = []
        for h, v in zip(headers, row_vals):
            h_clean = h.strip()
            v_clean = v.strip()
            if h_clean or v_clean:
                pairs.append(f"{h_clean}: {v_clean}")
        if not pairs:
            continue
        row_text = " | ".join(pairs)
        buffer.append(row_text)

        if len(buffer) >= rows_per_page:
            pages.append(DocumentContent(
                text="\n".join(buffer),
                page_number=page_num,
            ))
            buffer = []
            page_num += 1

    if buffer:
        pages.append(DocumentContent(
            text="\n".join(buffer),
            page_number=page_num,
        ))

    return pages


# ─── Excel (XLS / XLSX) ───────────────────────────────────────────────────────

def _find_header_row(all_rows: list) -> int:
    """
    Find the index of the real header row in an Excel sheet.
    Real headers: a row where >=2 cells are non-empty strings (not numbers/dates).
    Skips blank rows and rows that look like title rows (only 1 non-empty cell).
    Returns the row index (0-based), or 0 if nothing better found.
    """
    import datetime
    for i, row in enumerate(all_rows):
        if i > 15:  # headers are always in first 15 rows
            break
        str_cells = [
            c for c in row
            if c is not None
            and not isinstance(c, (int, float, datetime.datetime, datetime.date))
            and str(c).strip()
        ]
        # A header row typically has >=2 string columns
        if len(str_cells) >= 2:
            return i
    return 0


def _extract_excel(file_path: str) -> List[DocumentContent]:
    """
    Extracts all sheets from an Excel file.
    - Finds the real header row (skips blank/title rows)
    - Each data row → "Header: value | Header: value | ..." line
    - Numeric IDs stored as floats are converted to clean strings
    """
    pages: List[DocumentContent] = []
    try:
        import openpyxl
        wb = openpyxl.load_workbook(file_path, data_only=True)
        global_page = 1

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            all_rows = list(ws.iter_rows(values_only=True))

            if len(all_rows) < 2:
                continue

            # Find real header row
            header_idx = _find_header_row(all_rows)
            headers = [_cell_str(c) for c in all_rows[header_idx]]

            # Must have at least 2 non-empty headers
            if sum(1 for h in headers if h.strip()) < 2:
                continue

            data_rows = []
            for row in all_rows[header_idx + 1:]:
                vals = [_cell_str(c) for c in row]
                if not any(v.strip() for v in vals):
                    continue
                data_rows.append(vals)

            if not data_rows:
                continue

            sheet_pages = _rows_to_pages(headers, data_rows)
            for p in sheet_pages:
                p.page_number = global_page
                pages.append(p)
                global_page += 1

        wb.close()

    except ImportError:
        raise ValueError("openpyxl is required to read Excel files. Run: pip install openpyxl")
    except Exception as e:
        logger.error(f"Excel extraction failed for {file_path}: {e}")
        raise ValueError(f"Failed to parse Excel document: {str(e)}")

    return pages


# ─── CSV ─────────────────────────────────────────────────────────────────────

def _extract_csv(file_path: str) -> List[DocumentContent]:
    """
    Extracts a CSV file preserving all rows with header labels.
    Handles common encodings and delimiter variants.
    """
    pages: List[DocumentContent] = []
    try:
        import csv

        # Try utf-8 first, fall back to latin-1
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                with open(file_path, newline="", encoding=encoding) as f:
                    sample = f.read(4096)
                    f.seek(0)
                    dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
                    reader = csv.reader(f, dialect)
                    all_rows = list(reader)
                break
            except (UnicodeDecodeError, csv.Error):
                continue
        else:
            raise ValueError("Could not decode CSV file with any supported encoding.")

        if not all_rows:
            return pages

        headers = [h.strip() for h in all_rows[0]]
        data_rows = [[_cell_str(c) for c in row] for row in all_rows[1:] if any(c.strip() for c in row)]
        pages = _rows_to_pages(headers, data_rows)

    except Exception as e:
        logger.error(f"CSV extraction failed for {file_path}: {e}")
        raise ValueError(f"Failed to parse CSV file: {str(e)}")

    return pages


# ─── PDF ─────────────────────────────────────────────────────────────────────

def _extract_pdf(file_path: str) -> List[DocumentContent]:
    pages = []
    try:
        import fitz
        doc = fitz.open(file_path)
        for page_num in range(len(doc)):
            page = doc[page_num]
            raw = page.get_text("text") or ""
            cleaned = _clean_text(raw)
            if cleaned:
                pages.append(DocumentContent(text=cleaned, page_number=page_num + 1))
        doc.close()
    except Exception as e:
        logger.error(f"PyMuPDF extraction failed for {file_path}: {e}")
        raise ValueError(f"Failed to parse PDF document: {str(e)}")
    return pages


# ─── DOCX ────────────────────────────────────────────────────────────────────

def _extract_docx(file_path: str) -> List[DocumentContent]:
    pages = []
    try:
        import docx
        doc = docx.Document(file_path)
        para_texts: List[str] = []

        for para in doc.paragraphs:
            txt = para.text.strip()
            if txt:
                para_texts.append(txt)

        if not para_texts:
            return pages

        current: List[str] = []
        current_words = 0
        page_num = 1

        for para in para_texts:
            w = len(para.split())
            current.append(para)
            current_words += w
            if current_words >= 400:
                cleaned = _clean_text('\n'.join(current))
                if cleaned:
                    pages.append(DocumentContent(text=cleaned, page_number=page_num))
                current = []
                current_words = 0
                page_num += 1

        if current:
            cleaned = _clean_text('\n'.join(current))
            if cleaned:
                pages.append(DocumentContent(text=cleaned, page_number=page_num))

    except Exception as e:
        logger.error(f"DOCX extraction failed for {file_path}: {e}")
        raise ValueError(f"Failed to parse DOCX document: {str(e)}")
    return pages


# ─── TXT / MD ────────────────────────────────────────────────────────────────

def _extract_txt(file_path: str) -> List[DocumentContent]:
    pages = []
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        content = _clean_text(content)
        if not content:
            return pages

        paragraphs = [p.strip() for p in re.split(r'\n{2,}', content) if p.strip()]
        current: List[str] = []
        current_len = 0
        page_num = 1
        page_size = 2000

        for para in paragraphs:
            current.append(para)
            current_len += len(para)
            if current_len >= page_size:
                pages.append(DocumentContent(text='\n\n'.join(current), page_number=page_num))
                current = []
                current_len = 0
                page_num += 1

        if current:
            pages.append(DocumentContent(text='\n\n'.join(current), page_number=page_num))

    except Exception as e:
        logger.error(f"TXT extraction failed for {file_path}: {e}")
        raise ValueError(f"Failed to read TXT file: {str(e)}")
    return pages


# ─── Public API ───────────────────────────────────────────────────────────────

SUPPORTED_EXTENSIONS = {
    "pdf":  _extract_pdf,
    "docx": _extract_docx,
    "doc":  _extract_docx,
    "txt":  _extract_txt,
    "text": _extract_txt,
    "md":   _extract_txt,
    "xlsx": _extract_excel,
    "xls":  _extract_excel,
    "csv":  _extract_csv,
}


def extract_text_from_file(file_path: str, file_type: str) -> List[DocumentContent]:
    """
    Extracts cleaned, structured text from PDF, DOCX, TXT, CSV, XLS, XLSX.
    Returns a list of DocumentContent items (one per page / batch of rows).
    """
    ext = file_type.lower().strip(".")
    if not ext:
        ext = os.path.splitext(file_path)[1].lower().strip(".")

    extractor = SUPPORTED_EXTENSIONS.get(ext)
    if extractor is None:
        raise ValueError(
            f"Unsupported file format: .{ext}. "
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS.keys()))}"
        )

    pages = extractor(file_path)

    if not pages or all(not p.text.strip() for p in pages):
        raise ValueError("Could not extract any readable text from the document.")

    logger.info(f"Extracted {len(pages)} page(s)/batch(es) from '{os.path.basename(file_path)}' (.{ext})")
    return pages
