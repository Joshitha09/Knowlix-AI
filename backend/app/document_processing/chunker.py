"""
Knowlix AI — Document chunker

Key changes for tabular data (Excel/CSV):
  - Detects "row-format" pages (lines that look like "Col: val | Col: val")
  - Each row becomes its OWN chunk so it can be retrieved independently
  - Row chunks are never merged with other rows — IDs stay unambiguous
  - For prose (PDF/DOCX/TXT), uses sentence-aware overlapping chunking as before
"""
import re
import logging
from typing import List, Dict, Any

from app.config import settings
from app.document_processing.extractor import DocumentContent

logger = logging.getLogger("knowlix.chunker")


class ChunkData:
    def __init__(
        self,
        chunk_id: str,
        document_id: str,
        user_id: str,
        document_name: str,
        chunk_index: int,
        page_number: int,
        content: str,
        metadata: Dict[str, Any],
    ):
        self.chunk_id      = chunk_id
        self.document_id   = document_id
        self.user_id       = user_id
        self.document_name = document_name
        self.chunk_index   = chunk_index
        self.page_number   = page_number
        self.content       = content
        self.metadata      = metadata


# ─── Tabular row detection ────────────────────────────────────────────────────

# A row-format line: "Header: value | Header: value" OR ": value | Header: value"
# (handles leading blank-header fields from Excel sheets with empty first columns)
_ROW_LINE_RE = re.compile(r'^[^|\n]*:\s*[^|\n]*(\|[^|\n]*:\s*[^|\n]*)+$')


def _is_tabular_page(text: str) -> bool:
    """Return True if most lines look like 'Col: val | Col: val' rows."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if not lines:
        return False
    row_like = sum(1 for l in lines if _ROW_LINE_RE.match(l))
    return row_like / len(lines) >= 0.6   # 60 %+ of lines are row-format


# ─── Prose chunking (PDF / DOCX / TXT) ───────────────────────────────────────

def _split_into_sentences(text: str) -> List[str]:
    raw = re.split(r'(?<=[.!?])\s+', text)
    sentences = []
    for s in raw:
        for line in s.split('\n'):
            line = line.strip()
            if line:
                sentences.append(line)
    return sentences


def _prose_chunks(page_text: str, chunk_size: int, chunk_overlap: int) -> List[str]:
    sentences = _split_into_sentences(page_text)
    if not sentences:
        return []

    chunks: List[str] = []
    current: List[str] = []
    current_len = 0

    for sent in sentences:
        sent_len = len(sent)
        if current_len + sent_len > chunk_size and current:
            chunk_text = ' '.join(current).strip()
            if chunk_text:
                chunks.append(chunk_text)
            # Overlap: carry tail sentences forward
            overlap: List[str] = []
            overlap_len = 0
            for s in reversed(current):
                if overlap_len + len(s) <= chunk_overlap:
                    overlap.insert(0, s)
                    overlap_len += len(s)
                else:
                    break
            current = overlap
            current_len = overlap_len

        current.append(sent)
        current_len += sent_len

    if current:
        chunk_text = ' '.join(current).strip()
        if chunk_text:
            chunks.append(chunk_text)

    return chunks


# ─── Tabular chunking (Excel / CSV) ──────────────────────────────────────────

def _tabular_chunks(page_text: str) -> List[str]:
    """
    Each line of a tabular page is already one complete row.
    Return every non-empty line as its own chunk — never split or merge rows.
    """
    return [line.strip() for line in page_text.splitlines() if line.strip()]


# ─── Public API ──────────────────────────────────────────────────────────────

def chunk_document(
    pages: List[DocumentContent],
    document_id: str,
    user_id: str,
    document_name: str,
    chunk_size: int = None,
    chunk_overlap: int = None,
) -> List[ChunkData]:
    """
    Convert extracted pages into indexed chunks ready for embedding.

    Tabular pages  → one chunk per row  (exact-match friendly)
    Prose pages    → sentence-aware overlapping chunks (semantic-search friendly)
    """
    c_size    = chunk_size   or 400
    c_overlap = chunk_overlap or 100

    chunks: List[ChunkData] = []
    global_index = 0

    for page in pages:
        page_text = page.text.strip()
        if not page_text:
            continue

        if _is_tabular_page(page_text):
            raw_chunks = _tabular_chunks(page_text)
            is_tabular = True
        else:
            raw_chunks = _prose_chunks(page_text, c_size, c_overlap)
            is_tabular = False

        for raw in raw_chunks:
            cleaned = raw.strip()
            # Minimum noise filter — a row chunk can be short (e.g. "ID: 123 | Name: X")
            min_len = 10 if is_tabular else 30
            if len(cleaned) < min_len:
                continue

            chunk_id = f"{document_id}_{global_index}"
            metadata: Dict[str, Any] = {
                "chunk_id":      chunk_id,
                "document_id":   str(document_id),
                "user_id":       str(user_id),
                "document_name": str(document_name),
                "page_number":   int(page.page_number),
                "chunk_index":   int(global_index),
                "is_tabular":    is_tabular,
            }

            chunks.append(ChunkData(
                chunk_id=chunk_id,
                document_id=str(document_id),
                user_id=str(user_id),
                document_name=str(document_name),
                chunk_index=global_index,
                page_number=page.page_number,
                content=cleaned,
                metadata=metadata,
            ))
            global_index += 1

    logger.info(
        f"Chunked '{document_name}' → {len(chunks)} chunks "
        f"(chunk_size={c_size}, overlap={c_overlap})"
    )
    return chunks
