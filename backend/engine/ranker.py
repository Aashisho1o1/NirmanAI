"""Deterministic opportunity ranking. Pure: no I/O, no LLM."""
import re
from datetime import datetime, timezone

from backend.schemas import (
    Blocker,
    CompanyProfile,
    Opportunity,
    RankedOpportunity,
    SourceYield,
    SubScore,
    Tier,
    YieldBucket,
)

NAICS_MAX, CAPABILITY_MAX, GEO_CAPACITY_MAX = 30, 35, 35
STRONG, BORDERLINE = 75, 50
WEAK_CAPABILITY = 10
EXACT_NAICS_MIN = 22
SMALL_BUSINESS_CERTS = {"small_business", "sdvosb", "8a", "wosb", "hubzone"}
STOPWORDS = {"and", "or", "the", "of", "for", "a", "an", "to", "in", "on", "with", "system", "systems"}


def _stem(word: str) -> str:
    for suffix in ("ing", "ers", "es", "ed", "er", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _tokens(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS}


def eligible_set_asides(profile: CompanyProfile) -> set[str]:
    held = set(profile.certifications) | {"none"}
    if held & SMALL_BUSINESS_CERTS:
        held.add("small_business")
    return held


def _naics(opp: Opportunity, profile: CompanyProfile) -> SubScore:
    code = opp.naics_code
    primary = {n.code for n in profile.primary_naics}
    secondary = {n.code for n in profile.secondary_naics}
    sectors = {c[:3] for c in primary | secondary}
    if not code:
        score, reason = 10, "Opportunity lists no NAICS code"
    elif code in primary:
        score, reason = NAICS_MAX, f"Exact match on primary NAICS {code}"
    elif code in secondary:
        score, reason = 22, f"Exact match on secondary NAICS {code}"
    elif code[:3] in sectors:
        score, reason = 12, f"Same 3-digit sector ({code[:3]}) as your NAICS codes"
    else:
        score, reason = 0, f"NAICS {code} is outside your trades"
    return SubScore(name="naics", score=score, max=NAICS_MAX, reasons=[reason])


def _capability(opp: Opportunity, profile: CompanyProfile) -> SubScore:
    scope = _tokens(f"{opp.title} {opp.summary}")
    hits = [c for c in profile.capabilities if (t := _tokens(c)) and t <= scope]
    pp_overlap = max((len(_tokens(p.scope) & scope) for p in profile.past_performance), default=0)
    score = min(CAPABILITY_MAX, 12 * len(hits) + min(11, 3 * pp_overlap))
    reasons = [f"Scope matches capability: {c}" for c in hits] or ["No listed capability appears in the scope"]
    if pp_overlap:
        reasons.append(f"Past performance shares {pp_overlap} scope terms")
    return SubScore(name="capability", score=score, max=CAPABILITY_MAX, reasons=reasons)


def _geo_capacity(opp, profile, days_remaining, blockers, risks) -> SubScore:
    reasons: list[str] = []
    regions = {r.upper() for r in profile.service_regions}
    if "NATIONWIDE" in regions or (opp.state and opp.state.upper() in regions):
        geo = 15
        reasons.append(f"Place of performance {opp.state or 'unspecified'} is in your service area")
    elif not opp.state:
        geo = 8
        reasons.append("Place of performance not stated")
    else:
        geo = 0
        risks.append(f"Place of performance {opp.state} is outside your service regions")

    value = opp.estimated_value_usd
    if value is None:
        cap = 6
        risks.append("Estimated value not stated; confirm against bonding capacity")
    elif value > profile.bonding_capacity_usd:
        cap = 0
        blockers.append(Blocker(code="over_bonding", detail=f"Estimated ${value:,} exceeds bonding capacity ${profile.bonding_capacity_usd:,}"))
    elif value > profile.max_project_value_usd:
        cap = 4
        risks.append(f"Estimated ${value:,} exceeds your usual max project size")
    else:
        cap = 12
        reasons.append(f"Estimated ${value:,} is within bonding capacity")

    if days_remaining is None:
        time_pts = 4
        risks.append("No response deadline listed")
    elif days_remaining < 0:
        time_pts = 0
        blockers.append(Blocker(code="deadline_passed", detail="Response deadline has passed"))
    elif days_remaining < 7:
        time_pts = 1
        risks.append(f"Only {days_remaining} days to respond")
    elif days_remaining < 14:
        time_pts = 4
        reasons.append(f"{days_remaining} days to respond")
    else:
        time_pts = 8
        reasons.append(f"{days_remaining} days to respond")
    return SubScore(name="geo_capacity", score=geo + cap + time_pts, max=GEO_CAPACITY_MAX, reasons=reasons)


def tier_for(score: int, blockers: list[Blocker]) -> Tier:
    if blockers or score < BORDERLINE:
        return "poor_fit"
    return "strong_fit" if score >= STRONG else "borderline"


def rank_one(opp: Opportunity, profile: CompanyProfile, now: datetime) -> RankedOpportunity:
    blockers: list[Blocker] = []
    risks: list[str] = []
    if opp.set_aside not in eligible_set_asides(profile):
        blockers.append(Blocker(code="set_aside", detail=f"Set aside for {opp.set_aside.upper()}, which you do not hold"))
    days = None
    if opp.response_deadline:
        deadline = opp.response_deadline
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        days = (deadline - now).days
    subs = [_naics(opp, profile), _capability(opp, profile), _geo_capacity(opp, profile, days, blockers, risks)]
    score = sum(s.score for s in subs)
    naics, capability = subs[0], subs[1]
    if naics.score < EXACT_NAICS_MIN and capability.score < WEAK_CAPABILITY and score >= BORDERLINE:
        score = BORDERLINE - 1
        risks.append("Capped below Borderline: no exact NAICS match and little scope overlap")
    return RankedOpportunity(
        opportunity=opp, score=score, sub_scores=subs, blockers=blockers,
        risks=risks, tier=tier_for(score, blockers), days_remaining=days,
    )


def rank(opps: list[Opportunity], profile: CompanyProfile, now: datetime | None = None) -> list[RankedOpportunity]:
    now = now or datetime.now(timezone.utc)
    ranked = [rank_one(o, profile, now) for o in opps]
    return sorted(ranked, key=lambda r: (r.tier != "strong_fit", r.tier == "poor_fit", -r.score))


def yield_bucket(opp: Opportunity) -> YieldBucket:
    if opp.source == "sam_gov":
        return "sam_gov"
    return "highergov_sled" if opp.source_type == "sled" else "highergov_federal"


def source_yields(ranked: list[RankedOpportunity]) -> list[SourceYield]:
    groups: dict[YieldBucket, list[RankedOpportunity]] = {}
    for r in ranked:
        groups.setdefault(yield_bucket(r.opportunity), []).append(r)
    return [
        SourceYield(
            bucket=bucket,
            origin="live_api" if any(r.opportunity.data_origin == "live_api" for r in rs) else "cached_snapshot",
            match_count=len(rs),
            avg_score=round(sum(r.score for r in rs) / len(rs), 1),
            strong_fit_count=sum(r.tier == "strong_fit" for r in rs),
        )
        for bucket, rs in sorted(groups.items())
    ]
