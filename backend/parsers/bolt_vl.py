"""Bolt-VL parser stub. It is never available, so parse_pdf never picks it.

A real adapter reaches parity with ReductoParser when parse() returns a ParsedDocument with:
- one PageText per PDF page, numbered from 1 with no gaps (empty text for blank pages);
- page text that includes the plain text of every table on the page, so RFP quotes taken from
  tables still verify;
- each table as HTML in tables_html, and each block as (text, BBox) in boxes, with left, top,
  width and height normalized to 0..1 of the page;
- ParserUnavailable from parse() when its endpoint or key is missing, and UnreadableDocument
  when the model returns no text.
It also needs "bolt_vl" added to the parser Literal in parsers/base.py and in RFPCriteriaPlan.
"""
from pathlib import Path

from backend.parsers.base import ParsedDocument, ParserUnavailable


class BoltVlParser:
    name = "bolt_vl"

    def available(self) -> bool:
        return False

    def parse(self, path: Path, name: str) -> ParsedDocument:
        raise ParserUnavailable("the Bolt-VL parser is not implemented")
