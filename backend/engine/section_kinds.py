"""What each kind of proposal section says, built only from profile fields. Pure: no I/O, no LLM."""
import re
from dataclasses import dataclass
from typing import Callable

from backend.engine.ranker import eligible_set_asides
from backend.schemas import CompanyProfile, Opportunity, ProposalSection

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

Body = tuple[str, list[str]]  # (markdown, profile facts it used)
Template = Callable[[ProposalSection, CompanyProfile, Opportunity], Body]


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


def tokens(text: str) -> set[str]:
    return {w for w in _words(text) if w not in STOPWORDS}


def _money(usd: int) -> str:
    return f"${usd:,}"


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def _relevant_capabilities(p: CompanyProfile, opp: Opportunity) -> list[str]:
    scope = tokens(f"{opp.title} {opp.summary}")
    return [c for c in p.capabilities if tokens(c) & scope] or p.capabilities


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


def _hits(text: str) -> list[int]:
    """How many of each kind's keyword phrases appear in the text."""
    padded = f" {' '.join(_words(text))} "
    return [sum(f" {' '.join(_words(kw))} " in padded for kw in k.keywords) for k in KINDS]


def topics(text: str) -> list[Kind]:
    """Every kind the text mentions. A bond requirement that names the price is about both."""
    return [k for k, n in zip(KINDS, _hits(text)) if n]


def classify(section: ProposalSection) -> Kind:
    """The kind whose keyword phrases appear most often in the title and key; ties go to the earlier row."""
    hits = _hits(f"{section.title} {section.key}")
    return KINDS[hits.index(max(hits))] if max(hits) else UNKNOWN
