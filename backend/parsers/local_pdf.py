"""Offline PDF parser: pypdf for page text, pdfplumber for tables. Also wraps bundled plain-text RFPs."""
import html
import logging
from pathlib import Path

import pdfplumber
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from backend.parsers.base import PageText, ParsedDocument, UnreadableDocument

log = logging.getLogger(__name__)
MAX_PAGES = 150
MIN_TEXT_CHARS = 200


def parse_text(text: str, name: str) -> ParsedDocument:
    """Pages are separated by form feeds, as in the bundled sample RFPs."""
    pages = [PageText(page=i, text=t) for i, t in enumerate(text.split("\f"), start=1)]
    return ParsedDocument(name=name, parser="bundled_text", pages=pages)


def _table_html(rows: list[list[str | None]]) -> str:
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(cell or '')}</td>" for cell in row) + "</tr>" for row in rows
    )
    return f"<table>{body}</table>"


def _tables_by_page(path: Path) -> dict[int, list[str]]:
    """Tables are an optional extra: a pdfplumber failure costs the tables, not the document."""
    try:
        with pdfplumber.open(path) as pdf:
            return {p.page_number: [_table_html(t) for t in p.extract_tables()] for p in pdf.pages}
    except Exception:
        log.warning("pdfplumber table extraction failed for %s", path, exc_info=True)
        return {}


class LocalPdfParser:
    name = "local"

    def available(self) -> bool:
        return True

    def parse(self, path: Path, name: str) -> ParsedDocument:
        try:
            reader = PdfReader(path)
            page_count = len(reader.pages)
        except PyPdfError as exc:
            raise UnreadableDocument(f"{name} is not a readable PDF: {exc}") from exc
        if page_count > MAX_PAGES:
            raise UnreadableDocument(f"{name} has {page_count} pages; the limit is {MAX_PAGES}")
        try:
            texts = [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:  # pypdf raises many types on malformed content streams
            raise UnreadableDocument(f"{name} has a malformed text layer: {exc}") from exc
        if sum(len(t.strip()) for t in texts) < MIN_TEXT_CHARS:
            raise UnreadableDocument(f"{name} has no text layer; it is probably a scanned image")
        tables = _tables_by_page(path)
        pages = [PageText(page=i, text=t, tables_html=tables.get(i, [])) for i, t in enumerate(texts, start=1)]
        return ParsedDocument(name=name, parser="local", pages=pages)
