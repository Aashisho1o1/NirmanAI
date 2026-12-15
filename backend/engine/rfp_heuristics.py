"""Deterministic RFP extraction with regexes over page lines. Runs when no LLM is set or the LLM fails.

Quotes are cut from the page text, so they verify. Sections come from labeled headings ("Volume I -",
"Tab 2 -", "Factor 1 -") inside the proposal instructions (Section L or its equivalent). Criteria come
from "Factor N -" lines and the award basis inside the evaluation section (Section M or its equivalent).
"""
import re
from typing import NamedTuple

from backend.parsers.base import ParsedDocument
from backend.schemas import Citation, EvalCriterion, Opportunity, ProposalSection, Requirement, RFPCriteriaPlan

MAX_REQUIREMENTS = 25
MAX_QUOTE_CHARS = 400

L_HEADING = re.compile(
    r"SECTION L\b|INSTRUCTIONS,? CONDITIONS|INSTRUCTIONS TO (OFFERORS|BIDDERS|PROPOSERS)"
    r"|PROPOSAL (PREPARATION |SUBMISSION |SUBMITTAL )?INSTRUCTIONS"
    r"|(BID|PROPOSAL) (SUBMITTAL|SUBMISSION|PACKAGE) (REQUIREMENTS|INSTRUCTIONS|CONTENTS)", re.I)
M_HEADING = re.compile(r"SECTION M\b|EVALUATION (FACTORS|CRITERIA)|BASIS (FOR|OF) AWARD|AWARD CRITERIA", re.I)
LABELED = re.compile(
    r"^(?P<label>(?P<kind>volume|tab|factor)\s+(?:[IVX]+|\d+|[A-Z])\b)\s*[-–—:.]\s*(?P<title>[^(\n.:;]{3,90})", re.I)
CLAUSE = re.compile(r"^((?:[A-Z]\.)?\d+(?:\.\d+)*\.?)\s+")
LIST_ITEM = re.compile(r"^\([a-z0-9]{1,3}\)\s")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")
PAGE_LIMIT = re.compile(
    r"(?:not\s+(?:to\s+)?exceed|no\s+more\s+than|limited\s+to|maximum\s+of|up\s+to)\s+(?:[a-z-]+\s+)?"
    r"\(?(\d{1,3})\)?\s+pages?\b|(\d{1,3})[- ]page\s+(?:limit|maximum)", re.I)
WEIGHT = re.compile(r"(\d{1,3})\s*(%|percent\b|points\b)", re.I)
ORDER = re.compile(r"descending order of importance|(?:of )?equal importance|equally important", re.I)
PRICE_RELATION = re.compile(
    r"(?:significantly |approximately |somewhat )?(?:more important than|less important than|equal to)"
    r" (?:cost or )?price", re.I)
SHALL = re.compile(r"\b(?:shall|must)\b", re.I)
PRIORITY = re.compile(
    r"bond|guarantee|bid security|licen[sc]|site visit|pre-bid|pre-proposal|SF[ -]?1442|bid (?:proposal )?form"
    r"|calendar days|working days|SAM\.gov|regist|insurance|prevailing wage|VetCert|certif", re.I)
UNRESOLVED = re.compile(r"\bTBD\b|to be (?:determined|announced|provided|issued)|at a later date", re.I)
DATE = re.compile(
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{1,2},\s+\d{4}|\b\d{1,2}/\d{1,2}/\d{2,4}\b")
DUE = re.compile(r"\b(?:proposals?|offers?|bids?|quotes?|quotations?|responses?)\b.*"
                 r"\b(?:due|no later than|until|received by)\b", re.I)

# First match wins: LPTA solicitations often also say "best value".
AWARD_BASES = (
    (re.compile(r"lowest price[,\s]+technically acceptable|\bLPTA\b", re.I), "lpta",
     "Lowest price technically acceptable"),
    (re.compile(r"lowest\s+responsive,?\s+(?:and\s+)?responsible\s+(?:bidder|bid|offeror)", re.I), "lpta",
     "Lowest responsive and responsible bid"),
    (re.compile(r"best\s+value|trade-?off", re.I), "best_value", "Best value tradeoff"),
)
DEFAULT_OUTLINE = ("Technical Approach", "Management Plan and Schedule",
                   "Relevant Experience and Past Performance", "Price Proposal")
CAPABILITY_OUTLINE = ("Company Overview", "Relevant Experience", "Technical Capabilities",
                      "Business Size and Socioeconomic Status")


class Line(NamedTuple):
    page: int
    text: str


class Para(NamedTuple):
    page: int
    ref: str | None
    lines: list[str]

    @property
    def text(self) -> str:
        return " ".join(self.lines)


def normalize(text: str) -> str:
    """Lowercase alphanumerics separated by single spaces. Quotes and page text compare in this form."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def slug(text: str) -> str:
    return normalize(text).replace(" ", "_") or "section"


def unique_keys(titles: list[str]) -> list[str]:
    keys: list[str] = []
    for title in titles:
        key, n = slug(title), 2
        while key in keys:
            key, n = f"{slug(title)}_{n}", n + 1
        keys.append(key)
    return keys


def _clip(text: str) -> str:
    return text if len(text) <= MAX_QUOTE_CHARS else text[:MAX_QUOTE_CHARS].rsplit(" ", 1)[0]


def _is_heading(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return len(text) <= 100 and len(letters) >= 4 and sum(c.isupper() for c in letters) >= 0.8 * len(letters)


def _clause(text: str) -> tuple[str | None, str]:
    """Split a leading clause number such as "L.4.1" or "5." from the text. A bare number is not a clause."""
    m = CLAUSE.match(text)
    if not m or "." not in m.group(1):
        return None, text
    return m.group(1).rstrip("."), text[m.end():]


def _starts_paragraph(text: str) -> bool:
    return _is_heading(text) or _clause(text)[0] is not None or bool(LABELED.match(text) or LIST_ITEM.match(text))


def _paragraphs(lines: list[Line]) -> list[Para]:
    """Blank lines, headings, clause numbers, list items and page breaks start paragraphs. A plain
    heading is a paragraph of its own; a labeled one ("VOLUME I - ...") keeps the lines under it."""
    paras: list[Para] = []
    current: list[Line] = []

    def flush():
        if current:
            ref, first = _clause(current[0].text)
            paras.append(Para(current[0].page, ref, [first, *(ln.text for ln in current[1:])]))
            current.clear()

    for line in lines:
        if not line.text or _starts_paragraph(line.text) or (current and line.page != current[0].page):
            flush()
        if line.text:
            current.append(line)
            if _is_heading(line.text) and not LABELED.match(_clause(line.text)[1]):
                flush()
    flush()
    return paras


def _sentences(paras: list[Para]) -> list[tuple[Para, str]]:
    """A labeled heading line has no closing period, so it is split from the text under it."""
    chunks = [(p, c) for p in paras
              for c in ([p.lines[0], " ".join(p.lines[1:])] if LABELED.match(p.lines[0]) else [p.text])]
    return [(p, s) for p, c in chunks for s in SENTENCE_END.split(c) if s]


def _span(lines: list[Line], starts: list[int], stops: list[int]) -> list[Line] | None:
    """Lines after the last start heading, up to the next stop heading. The last start skips any table
    of contents, which lists the same headings earlier."""
    if not starts:
        return None
    start = starts[-1]
    end = next((i for i in stops if i > start), len(lines))
    return lines[start + 1:end]


def _sections(paras: list[Para], kinds: set[str]) -> tuple[list[ProposalSection], list[str]]:
    heads = [(p, m) for p in paras if (m := LABELED.match(p.lines[0])) and m["kind"].lower() in kinds]
    found, notes = [], []
    for n, (para, m) in enumerate(heads):
        title = m["title"].strip(" -–—")
        limit = PAGE_LIMIT.search(para.text)
        pages = int(limit.group(1) or limit.group(2)) if limit else None
        is_container = m["kind"].lower() == "volume" and n + 1 < len(heads) and heads[n + 1][1]["kind"].lower() != "volume"
        if is_container:
            if pages:
                notes.append(f"{title} has an overall limit of {pages} pages shared by its subsections.")
            continue
        quote = para.text[:limit.end()] if limit else m.group(0).rstrip()
        found.append((title, pages, Citation(quote=_clip(quote), page=para.page, section_ref=para.ref or m["label"])))
    keys = unique_keys([title for title, _, _ in found])
    sections = [ProposalSection(key=k, title=t, page_limit=p, citation=c) for k, (t, p, c) in zip(keys, found)]
    return sections, notes


def _outline(titles: tuple[str, ...]) -> list[ProposalSection]:
    return [ProposalSection(key=k, title=t, is_mandatory=False, citation=Citation(quote=""))
            for k, t in zip(unique_keys(list(titles)), titles)]


def _criteria(paras: list[Para]) -> tuple[list[EvalCriterion], list[str]]:
    sentences = _sentences(paras)
    basis = next(((method, name, p, s) for pattern, method, name in AWARD_BASES
                  for p, s in sentences if pattern.search(s)), None)
    method = basis[0] if basis else "unknown"
    notes = [] if basis else [
        "No basis for award (best value, LPTA, or lowest responsive and responsible bid) was found."]
    factors = [(p, m) for p in paras if (m := LABELED.match(p.lines[0])) and m["kind"].lower() == "factor"]
    if not factors:
        if basis is None:
            return [], notes
        _, name, para, sentence = basis
        citation = Citation(quote=_clip(sentence), page=para.page, section_ref=para.ref)
        return [EvalCriterion(name=name, method=method, citation=citation)], notes
    order = next((m.group(0).lower() for _, s in sentences if (m := ORDER.search(s))), None)
    relation = next((s for _, s in sentences if PRICE_RELATION.search(s)), None)
    names = [m["title"].strip(" -–—") for _, m in factors]
    non_price = [n for n in names if "price" not in n.lower()]
    criteria = []
    for (para, m), name in zip(factors, names):
        weight = WEIGHT.search(para.lines[0])
        if weight:
            weight_or_order = weight.group(1) + ("%" if weight.group(2).lower() in ("%", "percent") else " points")
        elif name not in non_price:
            weight_or_order = relation
        elif order and "descending" in order:
            weight_or_order = f"{non_price.index(name) + 1} of {len(non_price)}, {order}"
        else:
            weight_or_order = order
        citation = Citation(quote=_clip(para.lines[0]), page=para.page, section_ref=para.ref or m["label"])
        criteria.append(EvalCriterion(name=name, weight_or_order=weight_or_order, method=method, citation=citation))
    if not any(c.weight_or_order for c in criteria):
        notes.append("The RFP lists evaluation factors but does not state their weights or relative importance.")
    return criteria, notes


def _requirements(paras: list[Para]) -> list[Requirement]:
    seen: set[str] = set()
    found: list[tuple[Para, str]] = []
    for para, sentence in _sentences(paras):
        if SHALL.search(sentence) and (key := normalize(sentence)) not in seen:
            seen.add(key)
            found.append((para, _clip(sentence)))
    keep = sorted(sorted(range(len(found)), key=lambda i: not PRIORITY.search(found[i][1]))[:MAX_REQUIREMENTS])
    return [Requirement(id=f"R{n:02d}", text=found[i][1],
                        citation=Citation(quote=found[i][1], page=found[i][0].page, section_ref=found[i][0].ref))
            for n, i in enumerate(keep, start=1)]


def _open_questions(paras: list[Para], opportunity: Opportunity) -> list[str]:
    sentences = _sentences(paras)
    notes = [f"Unresolved in the RFP (page {p.page}): {s}" for p, s in sentences if UNRESOLVED.search(s)]
    if not any(DUE.search(s) and DATE.search(s) for _, s in sentences):
        deadline = opportunity.response_deadline
        notes.append("No proposal due date was found in the RFP text."
                     + (f" The notice lists {deadline:%B} {deadline.day}, {deadline.year}." if deadline else ""))
    return notes


def extract(doc: ParsedDocument, opportunity: Opportunity) -> RFPCriteriaPlan:
    lines = [Line(p.page, raw.strip()) for p in doc.pages for raw in p.text.splitlines()]
    l_heads = [i for i, ln in enumerate(lines) if _is_heading(ln.text) and L_HEADING.search(ln.text)]
    m_heads = [i for i, ln in enumerate(lines) if _is_heading(ln.text) and M_HEADING.search(ln.text)]
    instructions = _span(lines, l_heads, m_heads)
    evaluation = _span(lines, m_heads, l_heads)
    all_paras = _paragraphs(lines)

    if instructions is not None:
        sections, notes = _sections(_paragraphs(instructions), {"volume", "tab", "factor"})
    else:
        sections, notes = _sections(all_paras, {"volume", "tab"})
    if not sections and opportunity.source_type in ("p", "r") and instructions is None:
        sections = _outline(CAPABILITY_OUTLINE)
        notes.append(f"This notice is a {opportunity.notice_type} without proposal instructions. "
                     "The outline is a capability statement, not a proposal, and does not come from the RFP.")
    elif not sections:
        sections = _outline(DEFAULT_OUTLINE)
        notes.append("No proposal volumes or tabs were found in the RFP. "
                     "The outline is a generic default and does not come from the RFP.")
    elif not any(s.page_limit for s in sections):
        notes.append("No page limits were found in the proposal instructions. Confirm limits before drafting.")

    criteria, criteria_notes = _criteria(_paragraphs(evaluation) if evaluation is not None else all_paras)
    return RFPCriteriaPlan(
        opportunity_id=opportunity.id,
        document_name=doc.name,
        extraction_mode="heuristic",
        parser=doc.parser,
        required_proposal_sections=sections,
        evaluation_criteria=criteria,
        mandatory_requirements=_requirements(all_paras),
        missing_or_ambiguous_items=[*notes, *criteria_notes, *_open_questions(all_paras, opportunity)],
    )
