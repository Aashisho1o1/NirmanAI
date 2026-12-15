import pytest
from fpdf import FPDF

from backend.connectors.base import load_fixture
from backend.parsers import load_bundled_rfp, parse_pdf
from backend.parsers.base import ParserUnavailable, UnreadableDocument
from backend.parsers.bolt_vl import BoltVlParser
from backend.parsers.local_pdf import parse_text
from backend.parsers.reducto import ReductoParser, payload_to_document

BODY = "The Contractor shall furnish a performance bond equal to 100 percent of the contract price. " * 4


def write_pdf(path, pages: list[str], table: list[tuple[str, str]] | None = None):
    pdf = FPDF()
    pdf.set_font("Helvetica", size=11)
    for text in pages:
        pdf.add_page()
        if text:
            pdf.multi_cell(0, 6, text)
    if table:
        with pdf.table() as t:
            for cells in table:
                row = t.row()
                for cell in cells:
                    row.cell(cell)
    pdf.output(str(path))
    return path


def test_local_pdf_keeps_page_numbers_and_tables(tmp_path, monkeypatch):
    monkeypatch.delenv("REDUCTO_API_KEY", raising=False)
    path = write_pdf(tmp_path / "rfp.pdf", ["SECTION L - INSTRUCTIONS\n" + BODY, "SECTION M - EVALUATION\n" + BODY],
                     table=[("Factor", "Weight"), ("Technical Approach", "60%"), ("Price", "40%")])
    doc = parse_pdf(path, "rfp.pdf")
    assert (doc.name, doc.parser, [p.page for p in doc.pages]) == ("rfp.pdf", "local", [1, 2])
    assert "SECTION L" in doc.pages[0].text and "SECTION M" in doc.pages[1].text
    assert doc.pages[0].tables_html == []
    assert len(doc.pages[1].tables_html) == 1
    assert "<td>Technical Approach</td><td>60%</td>" in doc.pages[1].tables_html[0]


def test_blank_pdf_is_unreadable(tmp_path):
    with pytest.raises(UnreadableDocument):
        parse_pdf(write_pdf(tmp_path / "scan.pdf", ["", ""]), "scan.pdf")


def test_non_pdf_is_unreadable(tmp_path):
    path = tmp_path / "notes.pdf"
    path.write_text("this is a text file renamed to .pdf")
    with pytest.raises(UnreadableDocument):
        parse_pdf(path, "notes.pdf")


def test_pdf_over_page_limit_is_unreadable(tmp_path):
    path = write_pdf(tmp_path / "huge.pdf", [BODY] * 151)
    with pytest.raises(UnreadableDocument):
        parse_pdf(path, "huge.pdf")


def test_parse_text_splits_pages_on_form_feed():
    doc = parse_text("first page\fsecond page\fthird page", "sample.txt")
    assert doc.parser == "bundled_text"
    assert [(p.page, p.text) for p in doc.pages] == [(1, "first page"), (2, "second page"), (3, "third page")]


def block(page: int, content: str, kind: str = "Text") -> dict:
    return {"type": kind, "content": content, "bbox": {"left": 0.1, "top": 0.2, "width": 0.5, "height": 0.1, "page": page}}


REDUCTO_PAYLOAD = {
    "job_id": "job-1",
    "usage": {"num_pages": 3},
    "result": {"type": "full", "chunks": [
        {"blocks": [block(1, "SECTION L - INSTRUCTIONS", "Section Header"),
                    block(1, "Offerors shall submit two volumes.")]},
        {"blocks": [block(3, "<table><tr><td>Technical Approach</td><td>60%</td></tr></table>", "Table")]},
    ]},
}


def test_reducto_payload_maps_blocks_to_pages():
    doc = payload_to_document(REDUCTO_PAYLOAD, "rfp.pdf")
    assert (doc.parser, [p.page for p in doc.pages]) == ("reducto", [1, 2, 3])
    assert doc.pages[0].text == "SECTION L - INSTRUCTIONS\nOfferors shall submit two volumes."
    assert doc.pages[1].text == ""
    assert doc.pages[2].tables_html == ["<table><tr><td>Technical Approach</td><td>60%</td></tr></table>"]
    assert doc.pages[2].text == "Technical Approach 60%"
    text, box = doc.pages[0].boxes[1]
    assert text == "Offerors shall submit two volumes."
    assert (box.left, box.top, box.width, box.height) == (0.1, 0.2, 0.5, 0.1)


def test_reducto_unavailable_without_key(monkeypatch):
    monkeypatch.delenv("REDUCTO_API_KEY", raising=False)
    assert not ReductoParser().available()
    with pytest.raises(ParserUnavailable):
        ReductoParser().parse("rfp.pdf", "rfp.pdf")


def test_parse_pdf_falls_back_to_local_when_reducto_errors(tmp_path, monkeypatch):
    def broken(self, path, name):
        raise RuntimeError("Reducto returned 500")
    monkeypatch.setattr(ReductoParser, "available", lambda self: True)
    monkeypatch.setattr(ReductoParser, "parse", broken)
    doc = parse_pdf(write_pdf(tmp_path / "rfp.pdf", [BODY]), "rfp.pdf")
    assert doc.parser == "local"


def test_bolt_vl_stub_is_never_available():
    assert not BoltVlParser().available()
    with pytest.raises(ParserUnavailable):
        BoltVlParser().parse("rfp.pdf", "rfp.pdf")


def test_every_fixture_rfp_ref_has_a_labeled_bundled_rfp():
    refs = [o.rfp_ref for f in ("sam_gov.json", "highergov.json") for o in load_fixture(f) if o.rfp_ref]
    assert sorted(refs) == ["hydrant_sled_ca", "led_hines_va", "softener_nas_fallon"]
    for ref in refs:
        doc = load_bundled_rfp(ref)
        assert doc.pages[0].text.startswith("SAMPLE RFP (SYNTHETIC) — for demonstration only\n")
        assert len(doc.pages) >= 3


def test_bundled_rfp_rejects_paths():
    with pytest.raises(FileNotFoundError):
        load_bundled_rfp("../requirements")
