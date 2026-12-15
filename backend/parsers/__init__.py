import logging
from pathlib import Path

from backend.parsers.base import ParsedDocument
from backend.parsers.local_pdf import LocalPdfParser
from backend.parsers.reducto import ReductoParser

log = logging.getLogger(__name__)


def parse_pdf(path: Path, name: str) -> ParsedDocument:
    """Reducto when its key and SDK are present, else the local parser. Any Reducto failure falls back."""
    reducto = ReductoParser()
    if reducto.available():
        try:
            return reducto.parse(path, name)
        except Exception:
            log.warning("Reducto failed on %s; falling back to the local parser", name, exc_info=True)
    return LocalPdfParser().parse(path, name)

