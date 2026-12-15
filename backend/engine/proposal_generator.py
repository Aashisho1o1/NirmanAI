"""Confirmed RFP plan + saved profile -> grounded proposal draft. Pure: no network, no DB."""
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from pydantic import BaseModel

from backend.engine.ranker import eligible_set_asides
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

CALLOUT = re.compile(r"\[NEEDS HUMAN INPUT:\s*([^\]]+?)\s*\]")
STOPWORDS = {
    "a", "an", "and", "any", "all", "are", "as", "at", "be", "by", "each", "for", "from", "in", "is", "its",
    "of", "on", "or", "the", "their", "this", "that", "to", "with", "shall", "must", "will", "offeror",
    "offerors", "contractor", "contractors", "proposal", "submit", "provide", "include", "describe",
}
CERT_LABELS = {
    "small_business": "Small business",
    "sdvosb": "Service-disabled veteran-owned small business (SDVOSB)",
    "8a": "SBA 8(a) program participant",
    "wosb": "Women-owned small business (WOSB)",
    "hubzone": "HUBZone small business",
}
SYSTEM_PROMPT = (
    "You draft one section of a contractor's proposal for a U.S. public-sector construction bid. "
    "State only facts found in the COMPANY PROFILE. Never invent clients, projects, people, prices, dates, "
    "certifications, licenses, or numbers. Name only clients that appear in the profile's past_performance. "
    "Where the section needs a fact the profile lacks, write [NEEDS HUMAN INPUT: <what is needed>] in its place. "
    "Return the section body as Markdown in the `markdown` field, without the section title."
)

Body = tuple[str, list[str]]  # (markdown, profile facts it used)
Template = Callable[[ProposalSection, CompanyProfile, Opportunity], Body]


class SectionText(BaseModel):
    markdown: str


@dataclass(frozen=True)
class Kind:
    keywords: tuple[str, ...]
    template: Template
    narrative: bool = False
    always_needs: tuple[str, ...] = ()


def needs(what: str) -> str:
    return f"[NEEDS HUMAN INPUT: {what.replace('[', '(').replace(']', ')')}]"


def extract_needs_input(markdown: str) -> list[str]:
    return list(dict.fromkeys(CALLOUT.findall(markdown)))


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _words(text: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower())]


def _tokens(text: str) -> set[str]:
    return {w for w in _words(text) if w not in STOPWORDS}


def _money(usd: int) -> str:
    return f"${usd:,}"


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def _relevant_capabilities(p: CompanyProfile, opp: Opportunity) -> list[str]:
    scope = _tokens(f"{opp.title} {opp.summary}")
    return [c for c in p.capabilities if _tokens(c) & scope] or p.capabilities


def _summary(s: ProposalSection, p: CompanyProfile, opp: Opportunity) -> Body:
    sol = f" ({opp.solicitation_number})" if opp.solicitation_number else ""
    facts = [
        f"Capabilities: {', '.join(_relevant_capabilities(p, opp))}",
        f"Service regions: {', '.join(p.service_regions)}",
        f"Crew size: {p.crew_size}",
        f"Bonding capacity {_money(p.bonding_capacity_usd)}",
    ]
    intro = f"{p.company_name} submits this proposal to {opp.agency} for {opp.title}{sol}."
    return f"{intro}\n\n{p.about_summary}\n\n{_bullets(facts)}", facts


def _technical(s: ProposalSection, p: CompanyProfile, opp: Opportunity) -> Body:
    caps = _relevant_capabilities(p, opp)
    parts = [f"{p.company_name} brings these capabilities to the scope of {opp.title}:", _bullets(caps)]
    if p.key_equipment_or_licenses:
        parts.append(f"Licenses and key equipment: {', '.join(p.key_equipment_or_licenses)}.")
    parts.append(needs("Site-specific work sequence, means, and methods for this scope"))
    return "\n\n".join(parts), [f"Capabilities: {', '.join(caps)}", *_license_facts(p)]


def _management(s: ProposalSection, p: CompanyProfile, opp: Opportunity) -> Body:
    parts = [f"{p.company_name} will manage the work with its {p.crew_size}-person field crew."]
    if p.key_equipment_or_licenses:
        parts.append(f"Work will be performed under these licenses: {', '.join(p.key_equipment_or_licenses)}.")
    parts.append(needs("Quality control procedures, inspection and testing plan, and site safety plan for this project"))
    return "\n\n".join(parts), [f"Crew size: {p.crew_size}", *_license_facts(p)]


def _past_performance(s: ProposalSection, p: CompanyProfile, opp: Opportunity) -> Body:
    if not p.past_performance:
        return needs("Past projects of similar scope. The company profile lists none"), []
    blocks = [
        f"### {pp.client}\n\n- Scope: {pp.scope}\n- Contract value: {_money(pp.value_usd)}\n- Outcome: {pp.outcome}"
        for pp in p.past_performance
    ]
    intro = f"{p.company_name} has completed the following projects."
    return "\n\n".join([intro, *blocks]), [f"Past project: {pp.client} ({_money(pp.value_usd)})" for pp in p.past_performance]


def _certifications(s: ProposalSection, p: CompanyProfile, opp: Opportunity) -> Body:
    certs = [c for c in p.certifications if c != "none"]
    if not certs:
        return needs("Business size and socioeconomic status. The company profile lists no certifications"), []
    parts = [f"{p.company_name} holds these small-business certifications:", _bullets([CERT_LABELS[c] for c in certs])]
    if opp.set_aside != "none":
        label = CERT_LABELS[opp.set_aside]
        if opp.set_aside in eligible_set_asides(p):
            parts.append(f"This solicitation is set aside for: {label}. {p.company_name} qualifies.")
        else:
            parts.append(needs(f"The solicitation is set aside for {label}, which the profile does not list. Confirm eligibility"))
    return "\n\n".join(parts), [f"Certification: {c}" for c in certs]


def _personnel(s: ProposalSection, p: CompanyProfile, opp: Opportunity) -> Body:
    if not p.crew_size:
        return "", []
    return f"{p.company_name} will staff this project from its {p.crew_size}-person field crew.", [f"Crew size: {p.crew_size}"]


def _bonding(s: ProposalSection, p: CompanyProfile, opp: Opportunity) -> Body:
    cap = p.bonding_capacity_usd
    if not cap:
        return needs("Bonding capacity and surety. The company profile lists none"), []
    parts = [f"{p.company_name} has a bonding capacity of {_money(cap)}."]
    if opp.estimated_value_usd and opp.estimated_value_usd > cap:
        parts.append(needs(f"The estimated value of {_money(opp.estimated_value_usd)} exceeds the bonding capacity of {_money(cap)}. Confirm surety support"))
    return "\n\n".join(parts), [f"Bonding capacity {_money(cap)}"]


def _license_facts(p: CompanyProfile) -> list[str]:
    return [f"License or equipment: {x}" for x in p.key_equipment_or_licenses]


def _licenses(s: ProposalSection, p: CompanyProfile, opp: Opportunity) -> Body:
    if not p.key_equipment_or_licenses:
        return needs("Licenses and registrations required for this work. The company profile lists none"), []
    return f"{p.company_name} holds these licenses and key equipment:\n\n{_bullets(p.key_equipment_or_licenses)}", _license_facts(p)


def _blank(s: ProposalSection, p: CompanyProfile, opp: Opportunity) -> Body:
    return "", []


def _unknown(s: ProposalSection, p: CompanyProfile, opp: Opportunity) -> Body:
    asks = f'. The RFP asks: "{s.citation.quote}"' if s.citation.quote else ""
    return needs(f"Content for {s.title}{asks}"), []


KINDS: list[Kind] = [
    Kind(("price", "pricing", "cost", "bid schedule", "clin", "labor rate"), _blank,
         always_needs=("Unit prices, extended totals, and labor rates for every line item",)),
    Kind(("sf 1442", "1442", "bid form", "offer form", "standard form", "signed", "signature"), _blank,
         always_needs=("Signed and dated SF-1442 or agency bid form, with every amendment acknowledged",)),
    Kind(("past performance", "experience", "reference", "prior project", "relevant project", "similar project"), _past_performance),
    Kind(("certification", "small business", "socioeconomic", "set aside", "business size", "sdvosb", "8a", "hubzone", "wosb"), _certifications),
    Kind(("key personnel", "personnel", "staffing", "team", "organization", "organizational", "resume", "superintendent"), _personnel,
         always_needs=(
             "Name and qualifications of the full-time site superintendent",
             "Name and qualifications of the project manager",
             "Name and qualifications of the quality control manager",
         )),
    Kind(("bond", "bonding", "surety"), _bonding),
    Kind(("license", "licensing", "equipment"), _licenses),
    Kind(("schedule", "timeline", "milestone", "period of performance", "duration", "completion"), _blank, narrative=True,
         always_needs=("Mobilization, milestone, and completion dates",)),
    Kind(("management", "quality", "safety", "qc", "qa", "risk", "subcontract"), _management, narrative=True),
    Kind(("technical", "approach", "methodology", "method", "scope", "work plan", "work", "understanding"), _technical, narrative=True),
    Kind(("executive", "summary", "cover letter", "introduction", "overview"), _summary, narrative=True),
]
UNKNOWN = Kind((), _unknown, narrative=True)


def classify(section: ProposalSection) -> Kind:
    """The kind whose keyword phrases appear most often in the title and key; ties go to the earlier row."""
    text = f" {' '.join(_words(f'{section.title} {section.key}'))} "
    hits = [sum(f" {' '.join(_words(kw))} " in text for kw in k.keywords) for k in KINDS]
    return KINDS[hits.index(max(hits))] if max(hits) else UNKNOWN


def _best_key(text: str, sections: list[ProposalSection], kinds: dict[str, Kind]) -> str:
    """Most shared tokens wins; ties and no overlap fall to the earliest section."""
    words = _tokens(text)
    overlaps = [len(words & _tokens(f"{s.title} {s.key} {' '.join(kinds[s.key].keywords)}")) for s in sections]
    return sections[overlaps.index(max(overlaps))].key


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


def _clip(text: str, limit: int = 200) -> str:
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def _with_statuses(draft: ProposalDraft) -> ProposalDraft:
    open_keys = {s.key for s in draft.sections if s.needs_input}
    rows = [
        r.model_copy(update={"status": "needs_input" if r.section_key in open_keys or not r.evidence else "covered"})
        for r in draft.compliance
    ]
    return draft.model_copy(update={"compliance": rows})


def generate(plan: RFPCriteriaPlan, profile: CompanyProfile, opportunity: Opportunity, llm: LLMFn | None, now: datetime) -> ProposalDraft:
    included = [s for s in plan.required_proposal_sections if s.include]
    if not included:
        raise ValueError("The plan includes no proposal sections")
    kinds = {s.key: classify(s) for s in included}
    criterion_keys = [_best_key(c.name, included, kinds) for c in plan.evaluation_criteria]
    requirement_keys = [_best_key(r.text, included, kinds) for r in plan.mandatory_requirements]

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
        unanswered = [
            f'Show how we meet {r.id}: "{_clip(r.text)}"'
            for r, k in zip(plan.mandatory_requirements, requirement_keys)
            if k == s.key and (kind.narrative or not facts)
        ]
        gaps = [needs(n) for n in (*kind.always_needs, *unanswered)]
        markdown = "\n\n".join(part for part in [markdown, *(g for g in gaps if g not in markdown)] if part)
        sections.append(DraftSection(key=s.key, title=s.title, markdown=markdown, needs_input=extract_needs_input(markdown)))
        evidence[s.key] = facts

    rows = [TraceRow(criterion=c.name, section_key=k, evidence=evidence[k], status="covered")
            for c, k in zip(plan.evaluation_criteria, criterion_keys)]
    rows += [TraceRow(criterion=f"{r.id}: {r.text}", section_key=k, evidence=evidence[k], status="covered")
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
