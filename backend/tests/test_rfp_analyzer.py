from datetime import date

import pytest
from fpdf import FPDF

from backend.connectors.base import load_fixture
from backend.engine.rfp_analyzer import (
    ExtractedCriterion,
    ExtractedRequirement,
    ExtractedSection,
    RFPExtraction,
    analyze,
    verify_citations,
)
from backend.parsers import load_bundled_rfp, parse_pdf
from backend.parsers.local_pdf import parse_text
from backend.schemas import Citation

OPPS = {o.rfp_ref: o for f in ("sam_gov.json", "highergov.json")
        for o in load_fixture(f, today=date(2026, 12, 14)) if o.rfp_ref}

EXPECTED = {
    "softener_nas_fallon": {
        "sections": [("technical_approach_and_schedule", 8), ("relevant_experience", 6), ("past_performance", 4),
                     ("safety", 2), ("price_proposal", None)],
        "criteria": [
            ("Technical Approach and Schedule", "1 of 4, descending order of importance", "best_value"),
            ("Relevant Experience", "2 of 4, descending order of importance", "best_value"),
            ("Past Performance", "3 of 4, descending order of importance", "best_value"),
            ("Safety", "4 of 4, descending order of importance", "best_value"),
            ("Price", "All non-price factors, when combined, are approximately equal to price.", "best_value"),
        ],
        "requirements": [("performance bond (SF 25)", 2), ("license, classification C-1", 2),
                         ("bid guarantee (SF 24 bid bond)", 3), ("sign the SF 1442", 4),
                         ("within 120 calendar days", 2)],
        "notes": ["overall limit of 20 pages", "site visit date and time are to be announced"],
    },
    "led_hines_va": {
        "sections": [("technical_approach_and_phasing_plan", 10), ("relevant_experience", 6), ("past_performance", 3),
                     ("price_proposal", None), ("sdvosb_eligibility_and_representations", 5)],
        "criteria": [("Technical Approach and Phasing Plan", "35%", "best_value"),
                     ("Relevant Experience", "25%", "best_value"), ("Past Performance", "15%", "best_value"),
                     ("Price", "25%", "best_value")],
        "requirements": [("verified in the SBA Veteran Small Business Certification", 1),
                         ("bid guarantee of 20 percent", 2), ("within 270 calendar days", 2),
                         ("Performance and payment bonds", 2), ("completed SF 1442", 3)],
        "notes": ["number of phases is to be determined"],
    },
    "hydrant_sled_ca": {
        "sections": [("bid_proposal_form", None), ("bid_security", None), ("designation_of_subcontractors", None),
                     ("statement_of_qualifications", 5), ("non_collusion_declaration", None)],
        "criteria": [("Lowest responsive and responsible bid", None, "lpta")],
        "requirements": [("must attend the mandatory pre-bid meeting", 1), ("Class A (General Engineering)", 1),
                         ("bid security of ten percent", 2), ("Performance Bond and a Payment Bond", 2),
                         ("enter a unit price", 3), ("one hundred twenty (120) working days", 2)],
        "notes": ["amount to be determined in the Special Provisions"],
    },
}


def citations(plan):
    return [x.citation for x in (*plan.required_proposal_sections, *plan.evaluation_criteria,
                                 *plan.mandatory_requirements)]


def assert_matches_expected(plan, ref):
    want = EXPECTED[ref]
    assert [(s.key, s.page_limit) for s in plan.required_proposal_sections] == want["sections"]
    assert [(c.name, c.weight_or_order, c.method) for c in plan.evaluation_criteria] == want["criteria"]
    for phrase, page in want["requirements"]:
        hits = [r for r in plan.mandatory_requirements if phrase in r.text]
        assert [r.citation.page for r in hits] == [page], phrase
    for phrase in want["notes"]:
        assert any(phrase in note for note in plan.missing_or_ambiguous_items), phrase
    assert all(c.verified for c in citations(plan))


@pytest.mark.parametrize("ref", EXPECTED)
def test_heuristic_extracts_bundled_rfp(ref):
    doc = load_bundled_rfp(ref)
    plan = analyze(doc, OPPS[ref], None)
    assert (plan.extraction_mode, plan.parser, plan.opportunity_id) == ("heuristic", "bundled_text", OPPS[ref].id)
    assert_matches_expected(plan, ref)
    for c in citations(plan):
        assert " ".join(c.quote.split()) in " ".join(doc.pages[c.page - 1].text.split())


@pytest.mark.parametrize("ref", EXPECTED)
def test_bundled_rfp_printed_to_pdf_gives_the_same_plan(ref, tmp_path, monkeypatch):
    monkeypatch.delenv("REDUCTO_API_KEY", raising=False)
    pdf = FPDF()
    pdf.set_font("Helvetica", size=10)
    for page in load_bundled_rfp(ref).pages:
        pdf.add_page()
        pdf.multi_cell(0, 5, page.text.replace("—", "-"))
    pdf.output(str(tmp_path / "rfp.pdf"))
    plan = analyze(parse_pdf(tmp_path / "rfp.pdf", "rfp.pdf"), OPPS[ref], None)
    assert plan.parser == "local"
    assert_matches_expected(plan, ref)


def fake_llm(extraction, calls=None):
    def llm(system, user, model_cls):
        if calls is not None:
            calls.append((system, user, model_cls))
        return extraction
    return llm


NAVY_QUOTE = "Factor 1 - Technical Approach and Schedule (not to exceed eight (8) pages)"


def test_llm_plan_keeps_real_quotes_and_flags_fabricated_ones():
    doc = load_bundled_rfp("softener_nas_fallon")
    extraction = RFPExtraction(
        sections=[
            ExtractedSection(title="Technical Approach and Schedule", page_limit=8, quote=NAVY_QUOTE, page=1),
            ExtractedSection(title="Quality Control Plan", page_limit=10,
                             quote="Offerors shall submit a Quality Control Plan not to exceed ten pages.", page=3),
        ],
        evaluation_criteria=[ExtractedCriterion(name="Price", method="best_value", quote="Price", page=4)],
        requirements=[ExtractedRequirement(text="Bid guarantee", quote="bid guarantee (SF 24 bid bond)", page=3)],
        open_questions=["Site visit date is not set."],
    )
    calls = []
    plan = analyze(doc, OPPS["softener_nas_fallon"], fake_llm(extraction, calls))

    assert plan.extraction_mode == "llm"
    assert calls[0][2] is RFPExtraction and "[Page 3]" in calls[0][1]
    real, fabricated = plan.required_proposal_sections
    assert (real.key, real.citation.verified, real.citation.page) == ("technical_approach_and_schedule", True, 3)
    assert (fabricated.citation.verified, fabricated.citation.page) == (False, 3)
    assert plan.evaluation_criteria[0].citation.verified is False  # one word is not a quote
    assert plan.mandatory_requirements[0].citation.verified is True
    assert plan.missing_or_ambiguous_items == [
        "Site visit date is not set.",
        "2 of 4 quotes could not be found in the parsed RFP text and are marked unverified.",
    ]


@pytest.mark.parametrize("llm_result", [None, RFPExtraction(sections=[], evaluation_criteria=[], requirements=[])])
def test_llm_failure_falls_back_to_heuristic(llm_result):
    doc = load_bundled_rfp("led_hines_va")
    plan = analyze(doc, OPPS["led_hines_va"], fake_llm(llm_result))
    assert plan == analyze(doc, OPPS["led_hines_va"], None)
    assert plan.extraction_mode == "heuristic"


def test_verify_citations_ignores_a_claimed_verified_flag():
    doc = load_bundled_rfp("hydrant_sled_ca")
    plan = analyze(doc, OPPS["hydrant_sled_ca"], None)
    forged = plan.model_copy(update={"required_proposal_sections": [
        plan.required_proposal_sections[0].model_copy(update={"citation": Citation(
            quote="Bidders shall submit a 20-page technical narrative.", page=3, verified=True)})]})
    assert verify_citations(forged, doc).required_proposal_sections[0].citation.verified is False


SOURCES_SOUGHT = """SOURCES SOUGHT NOTICE
This is a sources sought notice for market research only. No solicitation is available.
Interested firms shall submit a capability statement describing experience with water treatment systems.
Responses must include the firm's UEI and size status."""


def test_sources_sought_without_instructions_gets_capability_outline():
    opp = OPPS["softener_nas_fallon"].model_copy(update={"source_type": "r", "notice_type": "Sources Sought"})
    plan = analyze(parse_text(SOURCES_SOUGHT, "notice.txt"), opp, None)
    assert plan.extraction_mode == "heuristic"
    assert [s.key for s in plan.required_proposal_sections] == [
        "company_overview", "relevant_experience", "technical_capabilities", "business_size_and_socioeconomic_status"]
    assert all(s.citation == Citation(quote="", verified=False) for s in plan.required_proposal_sections)
    assert any("capability statement, not a proposal" in n for n in plan.missing_or_ambiguous_items)
    assert [r.citation.verified for r in plan.mandatory_requirements] == [True, True]


def test_unstructured_solicitation_gets_default_outline_and_questions():
    opp = OPPS["softener_nas_fallon"]
    plan = analyze(parse_text("Replace two water softeners in Building 307.", "notes.txt"), opp, None)
    assert [s.key for s in plan.required_proposal_sections] == [
        "technical_approach", "management_plan_and_schedule", "relevant_experience_and_past_performance",
        "price_proposal"]
    assert all(not s.is_mandatory and not s.citation.verified and s.citation.quote == ""
               for s in plan.required_proposal_sections)
    assert plan.evaluation_criteria == [] and plan.mandatory_requirements == []
    notes = " ".join(plan.missing_or_ambiguous_items)
    assert "generic default" in notes
    assert "No basis for award" in notes
    assert "No proposal due date was found in the RFP text. The notice lists January 7, 2027." in notes


def test_factors_without_award_basis_or_weights_are_kept_and_flagged():
    text = "SECTION M - EVALUATION FACTORS\nFactor 1 - Technical Approach\nFactor 2 - Price\n"
    plan = analyze(parse_text(text, "m.txt"), OPPS["softener_nas_fallon"], None)
    assert [(c.name, c.weight_or_order, c.method, c.citation.verified) for c in plan.evaluation_criteria] == [
        ("Technical Approach", None, "unknown", True), ("Price", None, "unknown", True)]
    notes = " ".join(plan.missing_or_ambiguous_items)
    assert "No basis for award" in notes and "does not state their weights" in notes
