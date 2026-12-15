"""Document parser contract. Every parser returns a ParsedDocument; callers never know which ran."""
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel


class BBox(BaseModel):
    left: float
    top: float
    width: float
    height: float


class PageText(BaseModel):
    page: int  # 1-based
    text: str
    tables_html: list[str] = []
    boxes: list[tuple[str, BBox]] = []  # optional (block text, normalized bbox)


class ParsedDocument(BaseModel):
    name: str
    parser: Literal["reducto", "bolt_vl", "local", "bundled_text"]
    pages: list[PageText]

    @property
    def full_text(self) -> str:
        return "\n\n".join(p.text for p in self.pages)


class ParserUnavailable(RuntimeError):
    """Parser cannot run (no key, no SDK). Caller falls back to the local parser."""


class UnreadableDocument(ValueError):
    """PDF has no extractable text layer (likely scanned) or is malformed."""


class DocumentParser(Protocol):
    name: str

    def available(self) -> bool: ...

    def parse(self, path: Path, name: str) -> ParsedDocument: ...
