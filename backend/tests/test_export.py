import io

from docx import Document
from docx.enum.text import WD_COLOR_INDEX

from backend.engine.export import to_docx, to_markdown
from backend.engine.proposal_generator import apply_edit, generate
from backend.tests.test_proposal import APEX, NOW, OPP, SECTIONS, FakeLLM, make_plan

EXCLUDED = ("qc_safety",)
INCLUDED_TITLES = [t for k, t, _ in SECTIONS if k not in EXCLUDED]


def draft(llm=None):
    return generate(make_plan(exclude=EXCLUDED), APEX, OPP, llm, NOW)


def test_markdown_has_every_included_section_and_no_excluded_one():
    md = to_markdown(draft(), OPP, APEX)
    assert md.startswith(f"# {APEX.company_name}: proposal for {OPP.title}")
    for title in INCLUDED_TITLES:
        assert f"\n## {title}\n" in md
    assert "Quality Control and Safety Plan" not in md


def test_markdown_compliance_table_has_a_row_per_trace_row():
    d = draft()
    md = to_markdown(d, OPP, APEX)
    lines = md.splitlines()
    start = lines.index("| Criterion or requirement | Section | Evidence | Status |")
    rows = lines[start + 2 : start + 2 + len(d.compliance)]
    assert [r.split(" | ")[0].lstrip("| ") for r in rows] == [t.criterion for t in d.compliance]
    assert "| Price | Price Schedule | None | Needs input |" in rows
    assert any(r.startswith("| Past Performance | Past Performance | Past project: Naval Air Station Fallon ($310,000)") and r.endswith("| Needs input |") for r in rows)


def test_markdown_footer_states_mode_and_draft_status():
    assert "DRAFT for review" in to_markdown(draft(), OPP, APEX).splitlines()[-1]
    assert "Generation mode: template" in to_markdown(draft(), OPP, APEX)
    assert "Generation mode: llm" in to_markdown(draft(FakeLLM(reply="We will do the work.")), OPP, APEX)


def test_markdown_reflects_human_edits():
    d = apply_edit(draft(), "technical_approach", "We sequence one barracks at a time.", NOW)
    md = to_markdown(d, OPP, APEX)
    assert "We sequence one barracks at a time." in md
    assert "| Technical Approach | Technical Approach |" in md and "Revision 2" in md


def test_docx_reopens_with_sections_bullets_highlights_and_compliance_table():
    d = draft()
    doc = Document(io.BytesIO(to_docx(d, OPP, APEX)))
    paragraphs = doc.paragraphs
    headings = [p.text for p in paragraphs if p.style.name == "Heading 1"]
    assert headings == [*INCLUDED_TITLES, "Compliance matrix"]

    bullets = [p.text for p in paragraphs if p.style.name == "List Bullet"]
    assert f"Scope: {APEX.past_performance[0].scope}" in bullets
    assert "Naval Air Station Fallon" in [p.text for p in paragraphs if p.style.name == "Heading 2"]

    callout_runs = [r for p in paragraphs for r in p.runs if r.text.startswith("[NEEDS HUMAN INPUT")]
    assert callout_runs and all(r.font.highlight_color == WD_COLOR_INDEX.YELLOW for r in callout_runs)
    plain_runs = [r for p in paragraphs for r in p.runs if "Apex Mechanical" in r.text]
    assert plain_runs and all(r.font.highlight_color is None for r in plain_runs)

    [table] = doc.tables
    cells = [[c.text for c in row.cells] for row in table.rows]
    assert cells[0] == ["Criterion or requirement", "Section", "Evidence", "Status"]
    assert len(cells) == 1 + len(d.compliance)
    assert ["Price", "Price Schedule", "None", "Needs input"] in cells
    assert all(row[1] in (*INCLUDED_TITLES, "No section (unchecked)") for row in cells[1:])
    assert "Generation mode: template" in paragraphs[-1].text


def test_docx_renders_llm_markdown_bold_and_numbered_lists():
    reply = "Intro with **bold claim** here.\nSame paragraph.\n\n1. First step\n2. Second step"
    doc = Document(io.BytesIO(to_docx(draft(FakeLLM(reply=reply)), OPP, APEX)))
    texts = [p.text for p in doc.paragraphs]
    assert "Intro with bold claim here. Same paragraph." in texts
    assert any(r.bold and r.text == "bold claim" for p in doc.paragraphs for r in p.runs)
    assert [p.text for p in doc.paragraphs if p.style.name == "List Number"][:2] == ["First step", "Second step"]
