"""Proposal draft -> Markdown or .docx. Pure: returns text or bytes, writes no files."""
import io
import re

from docx import Document
from docx.enum.text import WD_COLOR_INDEX

from backend.schemas import CompanyProfile, Opportunity, ProposalDraft

INLINE = re.compile(r"(\[NEEDS HUMAN INPUT:[^\]]*\]|\*\*[^*]+\*\*)")
BLOCK_STYLES = (("## ", "Heading 2"), ("### ", "Heading 2"), ("#### ", "Heading 3"), ("- ", "List Bullet"), ("* ", "List Bullet"))
NUMBERED = re.compile(r"^\d+\.\s+")
TABLE_HEADER = ("Criterion or requirement", "Section", "Evidence", "Status")
STATUS_LABELS = {"covered": "Covered", "needs_input": "Needs input"}
MODE_NOTES = {
    "template": "Every section was assembled from the saved company profile by template. No language model was used.",
    "llm": "Narrative sections were written by a language model from the saved company profile. Check every claim before submission.",
}


def _title(opp: Opportunity, profile: CompanyProfile) -> str:
    return f"{profile.company_name}: proposal for {opp.title}"


def _details(draft: ProposalDraft, opp: Opportunity) -> list[str]:
    lines = [f"Agency: {opp.agency}"]
    if opp.solicitation_number:
        lines.append(f"Solicitation: {opp.solicitation_number}")
    if opp.response_deadline:
        lines.append(f"Response due: {opp.response_deadline:%Y-%m-%d %H:%M %Z}".rstrip())
    lines.append(f"Revision {draft.revision}, updated {draft.updated_at:%Y-%m-%d %H:%M %Z}".rstrip())
    return lines


def _rows(draft: ProposalDraft) -> list[tuple[str, str, str, str]]:
    titles = {s.key: s.title for s in draft.sections}
    return [
        (r.criterion, titles.get(r.section_key, "No section (unchecked)"), "; ".join(r.evidence) or "None", STATUS_LABELS[r.status])
        for r in draft.compliance
    ]


def _footer(draft: ProposalDraft) -> str:
    return f"DRAFT for review, not for submission. Generation mode: {draft.generation_mode}. {MODE_NOTES[draft.generation_mode]}"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def to_markdown(draft: ProposalDraft, opportunity: Opportunity, profile: CompanyProfile) -> str:
    parts = [f"# {_title(opportunity, profile)}", "\n".join(f"- {line}" for line in _details(draft, opportunity))]
    parts += [f"## {s.title}\n\n{s.markdown}" for s in draft.sections]
    table = [f"| {' | '.join(TABLE_HEADER)} |", "| --- | --- | --- | --- |"]
    table += [f"| {' | '.join(_cell(c) for c in row)} |" for row in _rows(draft)]
    parts += ["## Compliance matrix", "\n".join(table), f"---\n\n_{_footer(draft)}_"]
    return "\n\n".join(parts) + "\n"


def _add_runs(paragraph, text: str) -> None:
    for piece in INLINE.split(text):
        if piece.startswith("[NEEDS HUMAN INPUT"):
            paragraph.add_run(piece).font.highlight_color = WD_COLOR_INDEX.YELLOW
        elif piece.startswith("**") and piece.endswith("**") and len(piece) > 4:
            paragraph.add_run(piece[2:-2]).bold = True
        elif piece:
            paragraph.add_run(piece)


def _add_markdown(doc, markdown: str) -> None:
    """Headings, bullet and numbered lists, and paragraphs. Plain lines in a row join into one paragraph."""
    pending: list[str] = []

    def flush() -> None:
        if pending:
            _add_runs(doc.add_paragraph(), " ".join(pending))
            pending.clear()

    for raw in markdown.splitlines():
        line = raw.strip()
        style = next(((s, line[len(p):]) for p, s in BLOCK_STYLES if line.startswith(p)), None)
        if style is None and NUMBERED.match(line):
            style = ("List Number", NUMBERED.sub("", line))
        if style or not line:
            flush()
        if style:
            _add_runs(doc.add_paragraph(style=style[0]), style[1])
        elif line:
            pending.append(line)
    flush()


def to_docx(draft: ProposalDraft, opportunity: Opportunity, profile: CompanyProfile) -> bytes:
    doc = Document()
    doc.add_heading(_title(opportunity, profile), level=0)
    for line in _details(draft, opportunity):
        doc.add_paragraph(line)
    for s in draft.sections:
        doc.add_heading(s.title, level=1)
        _add_markdown(doc, s.markdown)

    doc.add_heading("Compliance matrix", level=1)
    table = doc.add_table(rows=1, cols=len(TABLE_HEADER))
    table.style = "Table Grid"
    for cell, text in zip(table.rows[0].cells, TABLE_HEADER):
        cell.text = text
        cell.paragraphs[0].runs[0].bold = True
    for row in _rows(draft):
        for cell, text in zip(table.add_row().cells, row):
            cell.text = text

    doc.add_paragraph().add_run(_footer(draft)).italic = True
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
