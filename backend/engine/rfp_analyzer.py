"""Turn a parsed RFP into an RFPCriteriaPlan. Pure: the LLM arrives as an injected LLMFn.

The LLM path makes one call for an RFPExtraction. When there is no LLM, the call returns None, or the
model finds no proposal sections, the heuristic extractor runs instead. Either way, verify_citations
checks every quote against the parsed text. Nothing the model says about verification is trusted.
"""
from typing import Literal

from pydantic import BaseModel, Field

from backend.engine.rfp_heuristics import MAX_REQUIREMENTS, extract, normalize, unique_keys
from backend.llm import LLMFn
from backend.parsers.base import ParsedDocument
from backend.schemas import Citation, EvalCriterion, Opportunity, ProposalSection, Requirement, RFPCriteriaPlan

MAX_PROMPT_CHARS = 120_000
MIN_QUOTE_WORDS = 3


class Quoted(BaseModel):
    quote: str = Field(description="Text copied character for character from the RFP")
    page: int | None = Field(default=None, description="Number from the [Page N] marker above the quote")
    section_ref: str | None = Field(default=None, description="RFP clause number, such as L.4.1")


class ExtractedSection(Quoted):
    title: str
    page_limit: int | None = Field(default=None, ge=1)
    is_mandatory: bool = True


class ExtractedCriterion(Quoted):
    name: str
    weight_or_order: str | None = None
    method: Literal["lpta", "best_value", "unknown"] = "unknown"


class ExtractedRequirement(Quoted):
    text: str


class RFPExtraction(BaseModel):
    sections: list[ExtractedSection]
    evaluation_criteria: list[ExtractedCriterion]
    requirements: list[ExtractedRequirement]
    open_questions: list[str] = []


SYSTEM_PROMPT = f"""You read a government RFP and list what a bidder's proposal must contain.
Return JSON matching the schema. Rules:
- Copy every "quote" character for character from the RFP text. Never paraphrase, summarize, fix
  typos, or join text from different places. Keep each quote under 300 characters.
- Set "page" to the number in the [Page N] marker above the quoted text.
- sections: only the volumes, tabs, or factors that the proposal instructions (Section L or its
  equivalent) tell bidders to submit, in the RFP's order, with the RFP's titles. Set page_limit only
  when the RFP states a limit for that section. Return no sections if the RFP has no instructions.
- evaluation_criteria: the evaluation factors (Section M or its equivalent). method is "lpta" for
  lowest price technically acceptable or lowest responsive and responsible bid, "best_value" for a
  tradeoff, and "unknown" otherwise. weight_or_order holds a stated weight, points, or rank.
- requirements: at most {MAX_REQUIREMENTS} SHALL or MUST obligations that affect eligibility or the
  submission, such as bonds, licenses, registrations, site visits, forms, and schedule.
- open_questions: facts a bidder needs that the RFP leaves missing, contradictory, or to be determined.
"""


def _user_prompt(doc: ParsedDocument, opp: Opportunity) -> tuple[str, int]:
    """The prompt and how many pages fit in it."""
    head = (f"Opportunity: {opp.title}\nAgency: {opp.agency}\nNotice type: {opp.notice_type}\n"
            f"Solicitation number: {opp.solicitation_number or 'not given'}\nSet-aside: {opp.set_aside}\n\n"
            f"RFP document: {doc.name}\n")
    parts, size = [head], len(head)
    for page in doc.pages:
        chunk = f"\n[Page {page.page}]\n{page.text}\n"
        if size + len(chunk) > MAX_PROMPT_CHARS:
            break
        parts.append(chunk)
        size += len(chunk)
    return "".join(parts), len(parts) - 1


def _cite(item: Quoted) -> Citation:
    return Citation(quote=item.quote, page=item.page, section_ref=item.section_ref)


def _from_llm(doc: ParsedDocument, opp: Opportunity, llm: LLMFn) -> RFPCriteriaPlan | None:
    prompt, pages_sent = _user_prompt(doc, opp)
    out = llm(SYSTEM_PROMPT, prompt, RFPExtraction)
    if out is None or not out.sections:
        return None
    keys = unique_keys([s.title for s in out.sections])
    notes = list(out.open_questions)
    if pages_sent < len(doc.pages):
        notes.append(f"Only pages 1 to {pages_sent} of {len(doc.pages)} fit in the model prompt.")
    return RFPCriteriaPlan(
        opportunity_id=opp.id,
        document_name=doc.name,
        extraction_mode="llm",
        parser=doc.parser,
        required_proposal_sections=[
            ProposalSection(key=k, title=s.title, page_limit=s.page_limit, is_mandatory=s.is_mandatory,
                            citation=_cite(s)) for k, s in zip(keys, out.sections)],
        evaluation_criteria=[
            EvalCriterion(name=c.name, weight_or_order=c.weight_or_order, method=c.method, citation=_cite(c))
            for c in out.evaluation_criteria],
        mandatory_requirements=[
            Requirement(id=f"R{n:02d}", text=r.text, citation=_cite(r))
            for n, r in enumerate(out.requirements[:MAX_REQUIREMENTS], start=1)],
        missing_or_ambiguous_items=notes,
    )


def verify_citations(plan: RFPCriteriaPlan, doc: ParsedDocument) -> RFPCriteriaPlan:
    """verified=True only when the normalized quote appears in the normalized text: the cited page first,
    then any other page (which becomes the cited page), then the whole document for quotes across pages."""
    pages = [(p.page, f" {normalize(p.text)} ") for p in doc.pages]
    full = f" {normalize(doc.full_text)} "

    def check(c: Citation) -> Citation:
        quote = normalize(c.quote)
        if len(quote.split()) < MIN_QUOTE_WORDS:
            return c.model_copy(update={"verified": False})
        needle = f" {quote} "
        for number, text in sorted(pages, key=lambda p: p[0] != c.page):
            if needle in text:
                return c.model_copy(update={"verified": True, "page": number})
        return c.model_copy(update={"verified": needle in full})

    return plan.model_copy(update={
        "required_proposal_sections": [
            s.model_copy(update={"citation": check(s.citation)}) for s in plan.required_proposal_sections],
        "evaluation_criteria": [
            c.model_copy(update={"citation": check(c.citation)}) for c in plan.evaluation_criteria],
        "mandatory_requirements": [
            r.model_copy(update={"citation": check(r.citation)}) for r in plan.mandatory_requirements],
    })


def analyze(doc: ParsedDocument, opportunity: Opportunity, llm: LLMFn | None) -> RFPCriteriaPlan:
    plan = (_from_llm(doc, opportunity, llm) if llm else None) or extract(doc, opportunity)
    plan = verify_citations(plan, doc)
    quoted = [x.citation for x in (*plan.required_proposal_sections, *plan.evaluation_criteria,
                                   *plan.mandatory_requirements) if x.citation.quote]
    unverified = sum(1 for c in quoted if not c.verified)
    if not unverified:
        return plan
    note = f"{unverified} of {len(quoted)} quotes could not be found in the parsed RFP text and are marked unverified."
    return plan.model_copy(update={"missing_or_ambiguous_items": [*plan.missing_or_ambiguous_items, note]})
