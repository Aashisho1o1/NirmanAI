import re
from datetime import date, datetime, timedelta, timezone

import pytest

from backend.engine.proposal_generator import apply_edit, extract_needs_input, generate
from backend.presets import PRESETS
from backend.schemas import (
    Citation,
    EvalCriterion,
    Opportunity,
    ProposalDraft,
    ProposalSection,
    Requirement,
    RFPCriteriaPlan,
)

NOW = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
APEX = next(p for p in PRESETS if p.id == "apex")
OTHER_CLIENTS = [pp.client for p in PRESETS if p.id != "apex" for pp in p.past_performance]
FABRICATED = "Hoover Dam Spillway Rehabilitation"
OPP = Opportunity(
    id="sam_gov:w912", source="sam_gov", source_type="o", solicitation_number="N62473-27-R-0001",
    title="Barracks Water Softener Replacement", agency="Department of the Navy", notice_type="Solicitation",
    naics_code="238220", set_aside="small_business", state="NV", posted_date=date(2026, 12, 1),
    estimated_value_usd=400_000, summary="Replace commercial water softeners and brine tanks in two barracks.",
    data_origin="cached_snapshot",
)


def cite(quote: str) -> Citation:
    return Citation(quote=quote, page=4, verified=True)


SECTIONS = [
    ("executive_summary", "Executive Summary", "Provide a one-page executive summary."),
    ("technical_approach", "Technical Approach", "Describe your approach to replacing the softeners."),
    ("past_performance", "Past Performance", "List up to three projects of similar scope."),
    ("key_personnel", "Key Personnel", "Identify the site superintendent and project manager."),
    ("qc_safety", "Quality Control and Safety Plan", "Describe the QC program and safety plan."),
    ("price_schedule", "Price Schedule", "Complete the price schedule for every CLIN."),
]
REQUIREMENTS = {
    "R1": "The Offeror SHALL list relevant past performance projects of similar scope.",
    "R2": "The Contractor SHALL maintain a site safety program meeting EM 385-1-1.",
}


def make_plan(exclude: tuple[str, ...] = (), custom: str = "Keep it under two pages.") -> RFPCriteriaPlan:
    return RFPCriteriaPlan(
        opportunity_id=OPP.id, document_name="rfp.pdf", extraction_mode="heuristic", parser="local",
        required_proposal_sections=[
            ProposalSection(key=k, title=t, citation=cite(q), include=k not in exclude) for k, t, q in SECTIONS
        ],
        evaluation_criteria=[
            EvalCriterion(name="Technical Approach", method="best_value", citation=cite("Technical approach is most important.")),
            EvalCriterion(name="Past Performance", method="best_value", citation=cite("Recent, relevant projects.")),
            EvalCriterion(name="Quality Control and Safety", method="best_value", citation=cite("QC and safety program.")),
            EvalCriterion(name="Price", method="best_value", citation=cite("Price is evaluated for reasonableness.")),
        ],
        mandatory_requirements=[Requirement(id=i, text=t, citation=cite(t)) for i, t in REQUIREMENTS.items()],
        missing_or_ambiguous_items=[],
        custom_instructions=custom,
    )


class FakeLLM:
    """Writes every section it is asked for, and tries to slip in a project the profile does not have."""

    def __init__(self, reply: str | None = f"We delivered the {FABRICATED} for the Bureau of Reclamation."):
        self.reply = reply
        self.prompts: list[str] = []

    def __call__(self, system, user, model_cls):
        self.prompts.append(user)
        return None if self.reply is None else model_cls(markdown=self.reply)


def section(draft: ProposalDraft, key: str):
    return next(s for s in draft.sections if s.key == key)


def rows_for(draft: ProposalDraft, criterion_prefix: str):
    return [r for r in draft.compliance if r.criterion.startswith(criterion_prefix)]


def all_text(draft: ProposalDraft) -> str:
    return "\n".join(s.markdown for s in draft.sections)


def test_one_section_per_included_plan_section_in_order():
    draft = generate(make_plan(), APEX, OPP, None, NOW)
    assert [(s.key, s.title) for s in draft.sections] == [(k, t) for k, t, _ in SECTIONS]
    assert (draft.generation_mode, draft.revision, draft.updated_at) == ("template", 1, NOW)


def test_template_draft_names_only_profile_projects_and_numbers():
    draft = generate(make_plan(), APEX, OPP, None, NOW)
    past = section(draft, "past_performance").markdown
    headings = re.findall(r"^### (.+)$", past, re.M)
    assert headings == [pp.client for pp in APEX.past_performance]
    for pp in APEX.past_performance:
        assert f"- Scope: {pp.scope}" in past and f"- Outcome: {pp.outcome}" in past
    text = all_text(draft)
    assert not any(name in text for name in OTHER_CLIENTS)
    allowed_amounts = {pp.value_usd for pp in APEX.past_performance} | {APEX.bonding_capacity_usd}
    assert {int(a.replace(",", "")) for a in re.findall(r"\$([\d,]+)", text)} <= allowed_amounts


def test_llm_never_writes_grounded_sections_even_when_it_fabricates():
    fake = FakeLLM()
    with_llm = generate(make_plan(), APEX, OPP, fake, NOW)
    template = generate(make_plan(), APEX, OPP, None, NOW)
    for key in ("past_performance", "key_personnel", "price_schedule"):
        assert section(with_llm, key).markdown == section(template, key).markdown
        assert FABRICATED not in section(with_llm, key).markdown
    asked = {re.search(r"^SECTION: (.+)$", p, re.M).group(1) for p in fake.prompts}
    assert asked == {"Executive Summary", "Technical Approach", "Quality Control and Safety Plan"}
    assert with_llm.generation_mode == "llm"


def test_llm_prompt_carries_only_the_section_context():
    fake = FakeLLM()
    generate(make_plan(custom="Stress our Nevada crews."), APEX, OPP, fake, NOW)
    tech = next(p for p in fake.prompts if "SECTION: Technical Approach" in p)
    assert "Describe your approach to replacing the softeners." in tech
    assert "Technical approach is most important." in tech
    assert "Stress our Nevada crews." in tech and APEX.company_name in tech and OPP.summary in tech
    assert "Recent, relevant projects." not in tech
    assert "List up to three projects of similar scope." not in tech
    assert not any(text in tech for text in REQUIREMENTS.values())


def test_llm_returning_none_falls_back_to_template():
    fake = FakeLLM(reply=None)
    draft = generate(make_plan(), APEX, OPP, fake, NOW)
    assert fake.prompts
    assert draft.generation_mode == "template"
    assert draft.sections == generate(make_plan(), APEX, OPP, None, NOW).sections


def test_price_section_asks_for_human_pricing_and_its_rows_need_input():
    draft = generate(make_plan(), APEX, OPP, FakeLLM(), NOW)
    price = section(draft, "price_schedule")
    assert "[NEEDS HUMAN INPUT:" in price.markdown and price.needs_input
    rows = [r for r in draft.compliance if r.section_key == "price_schedule"]
    assert [r.criterion for r in rows] == ["Price"]
    assert all(r.status == "needs_input" for r in rows)


def test_key_personnel_asks_for_named_superintendent():
    draft = generate(make_plan(), APEX, OPP, FakeLLM(), NOW)
    asks = " ".join(section(draft, "key_personnel").needs_input).lower()
    assert "site superintendent" in asks and "project manager" in asks


def test_mandatory_requirement_outside_profile_gets_a_callout():
    draft = generate(make_plan(), APEX, OPP, None, NOW)
    [r2] = rows_for(draft, "R2:")
    assert r2.section_key == "qc_safety" and r2.status == "needs_input"
    assert any("R2" in need for need in section(draft, "qc_safety").needs_input)


def test_requirement_is_not_covered_until_a_human_clears_its_callout():
    draft = generate(make_plan(), APEX, OPP, None, NOW)
    [r1] = rows_for(draft, "R1:")
    assert r1.section_key == "past_performance" and r1.status == "needs_input"
    assert "Past project: Naval Air Station Fallon ($310,000)" in r1.evidence
    [criterion] = rows_for(draft, "Past Performance")
    assert "Past project: Naval Air Station Fallon ($310,000)" in criterion.evidence

    confirmed = apply_edit(draft, "past_performance", "Reviewed: the three projects above are similar in scope.", NOW)
    assert [r.status for r in rows_for(confirmed, "R1:")] == ["covered"]


@pytest.mark.parametrize("text,evidence", [
    ("Performance and payment bonds of 100 percent of the contract price must be furnished.", "Bonding capacity $750,000"),
    ("The Contractor shall complete all work within 270 calendar days after the Notice to Proceed.", None),
])
def test_requirement_evidence_follows_its_own_topic_not_its_section(text, evidence):
    plan = make_plan()
    plan.mandatory_requirements = [Requirement(id="R9", text=text, citation=cite(text))]
    [row] = rows_for(generate(plan, APEX, OPP, None, NOW), "R9:")
    assert row.status == "needs_input"
    assert not [e for e in row.evidence if e.startswith("Past project")]
    assert (evidence in row.evidence) if evidence else row.evidence == []


def test_unchecked_sections_are_omitted_everywhere():
    draft = generate(make_plan(exclude=("qc_safety", "key_personnel")), APEX, OPP, FakeLLM(), NOW)
    keys = {s.key for s in draft.sections}
    assert keys == {"executive_summary", "technical_approach", "past_performance", "price_schedule"}
    assert {r.section_key for r in draft.compliance} <= keys | {""}
    assert len(draft.compliance) == 6
    assert "Quality Control and Safety Plan" not in all_text(draft)


def test_editing_out_a_callout_flips_its_rows_to_covered():
    draft = generate(make_plan(), APEX, OPP, None, NOW)
    [tech] = rows_for(draft, "Technical Approach")
    assert tech.section_key == "technical_approach" and tech.status == "needs_input"

    later = NOW + timedelta(hours=1)
    edited = apply_edit(draft, "technical_approach", "We sequence one barracks at a time.", later)
    [tech] = rows_for(edited, "Technical Approach")
    assert tech.status == "covered"
    assert section(edited, "technical_approach").needs_input == []
    assert (edited.revision, edited.updated_at) == (2, later)

    reopened = apply_edit(edited, "technical_approach", "[NEEDS HUMAN INPUT: Outage windows]", later)
    assert section(reopened, "technical_approach").needs_input == ["Outage windows"]
    assert rows_for(reopened, "Technical Approach")[0].status == "needs_input"
    assert reopened.revision == 3


def test_apply_edit_rejects_unknown_or_excluded_section():
    draft = generate(make_plan(exclude=("qc_safety",)), APEX, OPP, None, NOW)
    with pytest.raises(KeyError):
        apply_edit(draft, "qc_safety", "text", NOW)


def test_plan_with_no_included_sections_is_rejected():
    with pytest.raises(ValueError):
        generate(make_plan(exclude=tuple(k for k, _, _ in SECTIONS)), APEX, OPP, None, NOW)


def test_section_titles_route_to_the_right_content():
    plan = make_plan().model_copy(update={"required_proposal_sections": [
        ProposalSection(key="kp_exp", title="Key Personnel Experience", citation=cite("Resumes.")),
        ProposalSection(key="corp_exp", title="Corporate Experience", citation=cite("Similar work.")),
        ProposalSection(key="status", title="Small Business Status", citation=cite("State your size status.")),
        ProposalSection(key="other", title="Attachment J-7", citation=cite("Complete Attachment J-7.")),
    ]})
    opp = OPP.model_copy(update={"set_aside": "8a"})
    draft = generate(plan, APEX, opp, None, NOW)
    assert "site superintendent" in " ".join(section(draft, "kp_exp").needs_input).lower()
    assert "Naval Air Station Fallon" in section(draft, "corp_exp").markdown
    status = section(draft, "status")
    assert "Small business" in status.markdown and "SDVOSB" not in status.markdown
    assert any("8(a)" in need for need in status.needs_input)
    assert any("Complete Attachment J-7." in need for need in section(draft, "other").needs_input)


def test_extract_needs_input_reads_every_callout_once():
    md = "Intro [NEEDS HUMAN INPUT: Start date]\n\n- [NEEDS HUMAN INPUT:  Unit prices ] and [NEEDS HUMAN INPUT: Start date]"
    assert extract_needs_input(md) == ["Start date", "Unit prices"]
    assert extract_needs_input("All facts present.") == []


def test_criteria_for_unchecked_sections_are_unassigned_and_need_input():
    draft = generate(make_plan(exclude=("qc_safety",)), APEX, OPP, None, NOW)
    [row] = rows_for(draft, "Quality Control and Safety")
    assert row.section_key == "" and row.status == "needs_input" and row.evidence == []
    assert section(draft, "executive_summary").key not in {r.section_key for r in rows_for(draft, "Quality")}


def test_llm_claims_not_in_profile_are_flagged_for_review():
    draft = generate(make_plan(), APEX, OPP, FakeLLM("We completed a $2,400,000 job for the Bureau of Reclamation."), NOW)
    flags = " ".join(section(draft, "technical_approach").needs_input)
    assert "$2,400,000" in flags and "Bureau of Reclamation" in flags


def test_llm_claims_backed_by_profile_are_not_flagged():
    reply = "Like our $310,000 softener job at Naval Air Station Fallon, we will serve the Department of the Navy."
    draft = generate(make_plan(), APEX, OPP, FakeLLM(reply), NOW)
    assert not [n for n in section(draft, "technical_approach").needs_input if n.startswith("Verify")]


def test_tie_between_checked_and_unchecked_section_goes_to_the_checked_one():
    plan = make_plan()
    plan.required_proposal_sections.insert(2, ProposalSection(
        key="relevant_experience", title="Relevant Experience", citation=cite("Describe relevant experience."), include=False))
    [row] = rows_for(generate(plan, APEX, OPP, None, NOW), "Past Performance")
    assert row.section_key == "past_performance"


def test_filling_in_a_price_section_marks_its_row_covered():
    draft = generate(make_plan(), APEX, OPP, None, NOW)
    edited = apply_edit(draft, "price_schedule", "CLIN 0001: $395,000 (entered by estimator).", NOW)
    assert [r.status for r in rows_for(edited, "Price")] == ["covered"]
