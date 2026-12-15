import logging
import re
from pathlib import Path

from backend.parsers.base import ParsedDocument
from backend.parsers.local_pdf import LocalPdfParser, parse_text
from backend.parsers.reducto import ReductoParser

log = logging.getLogger(__name__)
BUNDLED_RFPS = Path(__file__).resolve().parent.parent / "rfps"


def parse_pdf(path: Path, name: str) -> ParsedDocument:
    """Reducto when its key and SDK are present, else the local parser. Any Reducto failure falls back."""
    reducto = ReductoParser()
    if reducto.available():
        try:
            return reducto.parse(path, name)
        except Exception:
            log.warning("Reducto failed on %s; falling back to the local parser", name, exc_info=True)
    return LocalPdfParser().parse(path, name)


def load_bundled_rfp(rfp_ref: str) -> ParsedDocument:
    """Sample RFP text shipped in backend/rfps, keyed by Opportunity.rfp_ref."""
    if not re.fullmatch(r"[a-z0-9_]+", rfp_ref):
        raise FileNotFoundError(f"no bundled RFP named {rfp_ref!r}")
    name = f"{rfp_ref}.txt"
    return parse_text((BUNDLED_RFPS / name).read_text(encoding="utf-8"), name)
