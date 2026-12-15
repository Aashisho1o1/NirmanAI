"""Confirmed RFP plan + saved profile -> grounded proposal draft. Pure: no network, no DB."""
import re
from datetime import datetime

from pydantic import BaseModel

from backend.engine.section_kinds import Kind, classify, extract_needs_input, needs, tokens, topics
from backend.llm import LLMFn
from backend.schemas import (
    CompanyProfile,
    DraftSection,
    EvalCriterion,
    Opportunity,
    ProposalDraft,
    ProposalSection,
    RFPCriteriaPlan,
    TraceRow,
)

SYSTEM_PROMPT = (
    "You draft one section of a contractor's proposal for a U.S. public-sector construction bid. "
    "State only facts found in the COMPANY PROFILE. Never invent clients, projects, people, prices, dates, "
    "certifications, licenses, or numbers. Name only clients that appear in the profile's past_performance. "
    "Where the section needs a fact the profile lacks, write [NEEDS HUMAN INPUT: <what is needed>] in its place. "
    "Return the section body as Markdown in the `markdown` field, without the section title."
)


MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(million|m\b|k\b|thousand)?", re.IGNORECASE)
ORG = re.compile(
    r"\b(?:(?:Department|Bureau|Office|City|County|Port|Town|Village|Corps) of (?:the )?[A-Z][\w.-]*(?: [A-Z][\w.-]*)*"
    r"|(?:Fort|Camp|Joint Base|Naval [A-Z]\w+ [A-Z]\w+) [A-Z]\w+"
    r"|[A-Z]\w+(?: [A-Z]\w+)* (?:Air Force Base|AFB|Medical Center|Hospital|School District|Water District))"
)
SCALE = {"million": 1_000_000, "m": 1_000_000, "k": 1_000, "thousand": 1_000}


class SectionText(BaseModel):
    markdown: str


def _best_key(text: str, sections: list[ProposalSection], kinds: dict[str, Kind]) -> str:
    """Matches against every plan section, checked or not. Ties and no overlap fall to the earliest
    included section. A best match on an unchecked section returns "" so the row shows as unassigned."""
    words = tokens(text)
    overlaps = [len(words & tokens(f"{s.title} {s.key} {' '.join(kinds[s.key].keywords)}")) for s in sections]
    if max(overlaps) == 0:
        return next(s.key for s in sections if s.include)
    tied = [s for s, n in zip(sections, overlaps) if n == max(overlaps)]
    return next((s.key for s in tied if s.include), "")


def _prompt(s: ProposalSection, criteria: list[EvalCriterion], plan: RFPCriteriaPlan, p: CompanyProfile, opp: Opportunity) -> str:
    graded = "\n".join(f'- {c.name}: "{c.citation.quote}"' for c in criteria) or "- none listed"
    parts = [
        f"OPPORTUNITY: {opp.title}, issued by {opp.agency}.\n{opp.summary}".strip(),
        f'SECTION: {s.title}\nRFP INSTRUCTION FOR THIS SECTION: "{s.citation.quote}"',
        f"EVALUATION CRITERIA FOR THIS SECTION:\n{graded}",
        f"CUSTOM INSTRUCTIONS: {plan.custom_instructions}" if plan.custom_instructions else "",
        f"COMPANY PROFILE (JSON):\n{p.model_dump_json(exclude={'id', 'updated_at'})}",
    ]
    return "\n\n".join(part for part in parts if part)


def _usd(number: str, scale: str | None) -> int:
    return round(float(number.replace(",", "")) * SCALE.get((scale or "").lower(), 1))


def unsupported_claims(markdown: str, profile: CompanyProfile, opportunity: Opportunity, quote: str) -> list[str]:
    """Dollar amounts and organization names in LLM text that the profile, notice, and RFP quote do not contain."""
    source = f"{profile.model_dump_json()} {opportunity.title} {opportunity.agency} {opportunity.summary} {quote}"
    known_usd = {_usd(m[1], m[2]) for m in MONEY.finditer(source)} | {
        profile.bonding_capacity_usd, profile.max_project_value_usd, *(pp.value_usd for pp in profile.past_performance)}
    lowered = source.lower()
    flags = [m[0].strip() for m in MONEY.finditer(markdown) if _usd(m[1], m[2]) not in known_usd]
    orgs = (m[0].rstrip(".-") for m in ORG.finditer(markdown))
    flags += [o for o in orgs if o.lower() not in lowered]
    return list(dict.fromkeys(flags))


def _clip(text: str, limit: int = 200) -> str:
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def _topic_facts(text: str, section: ProposalSection, profile: CompanyProfile, opp: Opportunity) -> list[str]:
    """Profile facts on the requirement's own topics, shown as evidence. They never prove it is met."""
    return [fact for k in topics(text) if not k.narrative for fact in k.template(section, profile, opp)[1]]


def _with_statuses(draft: ProposalDraft) -> ProposalDraft:
    open_keys = {s.key for s in draft.sections if s.needs_input}
    rows = [
        r.model_copy(update={"status": "needs_input" if not r.section_key or r.section_key in open_keys else "covered"})
        for r in draft.compliance
    ]
    return draft.model_copy(update={"compliance": rows})


def generate(plan: RFPCriteriaPlan, profile: CompanyProfile, opportunity: Opportunity, llm: LLMFn | None, now: datetime) -> ProposalDraft:
    included = [s for s in plan.required_proposal_sections if s.include]
    if not included:
        raise ValueError("The plan includes no proposal sections")
    every = plan.required_proposal_sections
    kinds = {s.key: classify(s) for s in every}
    criterion_keys = [_best_key(c.name, every, kinds) for c in plan.evaluation_criteria]
    requirement_keys = [_best_key(r.text, every, kinds) for r in plan.mandatory_requirements]

    sections: list[DraftSection] = []
    evidence: dict[str, list[str]] = {}
    llm_used = False
    for s in included:
        kind = kinds[s.key]
        markdown, facts = kind.template(s, profile, opportunity)
        if kind.narrative and llm:
            criteria = [c for c, k in zip(plan.evaluation_criteria, criterion_keys) if k == s.key]
            out = llm(SYSTEM_PROMPT, _prompt(s, criteria, plan, profile, opportunity), SectionText)
            if out and out.markdown.strip():
                markdown, llm_used = out.markdown.strip(), True
                markdown += "".join(
                    f"\n\n{needs(f'Verify claim not found in company profile: {c}')}"
                    for c in unsupported_claims(markdown, profile, opportunity, s.citation.quote))
        # Code cannot prove a SHALL/MUST is met, so each one stays open until a human clears its callout.
        unanswered = [
            f'Show how we meet {r.id}: "{_clip(r.text)}"'
            for r, k in zip(plan.mandatory_requirements, requirement_keys)
            if k == s.key
        ]
        gaps = [needs(n) for n in (*kind.always_needs, *unanswered)]
        markdown = "\n\n".join(part for part in [markdown, *(g for g in gaps if g not in markdown)] if part)
        sections.append(DraftSection(key=s.key, title=s.title, markdown=markdown, needs_input=extract_needs_input(markdown)))
        evidence[s.key] = facts

    rows = [TraceRow(criterion=c.name, section_key=k, evidence=evidence.get(k, []), status="covered")
            for c, k in zip(plan.evaluation_criteria, criterion_keys)]
    rows += [TraceRow(criterion=f"{r.id}: {r.text}", section_key=k,
                      evidence=_topic_facts(r.text, every[0], profile, opportunity), status="covered")
             for r, k in zip(plan.mandatory_requirements, requirement_keys)]
    return _with_statuses(ProposalDraft(
        id=f"{opportunity.id}:{profile.id}",
        opportunity_id=opportunity.id,
        profile_id=profile.id,
        plan=plan,
        sections=sections,
        compliance=rows,
        generation_mode="llm" if llm_used else "template",
        updated_at=now,
    ))


def apply_edit(draft: ProposalDraft, section_key: str, markdown: str, now: datetime) -> ProposalDraft:
    if all(s.key != section_key for s in draft.sections):
        raise KeyError(section_key)
    sections = [
        s.model_copy(update={"markdown": markdown, "needs_input": extract_needs_input(markdown)}) if s.key == section_key else s
        for s in draft.sections
    ]
    return _with_statuses(draft.model_copy(update={"sections": sections, "revision": draft.revision + 1, "updated_at": now}))
