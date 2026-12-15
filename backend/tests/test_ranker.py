from datetime import date, datetime, timedelta, timezone

import pytest

from backend.engine.ranker import rank, rank_one, source_yields, tier_for
from backend.presets import PRESETS
from backend.schemas import Blocker, CompanyProfile, Opportunity

NOW = datetime(2026, 12, 14, tzinfo=timezone.utc)
APEX, BRIGHTGRID = PRESETS


def opp(id, **kw) -> Opportunity:
    base = dict(
        id=id, source="sam_gov", source_type="o", title="", agency="GSA", notice_type="Solicitation",
        naics_code=None, set_aside="none", state=None, posted_date=date(2026, 12, 1),
        response_deadline=NOW + timedelta(days=30), estimated_value_usd=400_000, summary="",
        data_origin="cached_snapshot",
    )
    return Opportunity(**(base | kw))


SOFTENER = opp("sam_gov:soft", title="Water Softener Replacement", summary="Replace commercial water softener and brine tank at barracks",
               naics_code="238220", set_aside="small_business", state="NV")
LED = opp("sam_gov:led", title="LED Lighting Retrofit", summary="LED lighting retrofit with lighting controls in admin building",
          naics_code="238210", set_aside="sdvosb", state="IL")
FIXTURES = [SOFTENER, LED]


def by_id(ranked):
    return {r.opportunity.id: r for r in ranked}


def test_switching_company_reorders_same_opportunities():
    assert [r.opportunity.id for r in rank(FIXTURES, APEX, NOW)] == ["sam_gov:soft", "sam_gov:led"]
    assert [r.opportunity.id for r in rank(FIXTURES, BRIGHTGRID, NOW)] == ["sam_gov:led", "sam_gov:soft"]


def test_water_softener_is_strong_fit_for_apex():
    r = rank_one(SOFTENER, APEX, NOW)
    assert r.tier == "strong_fit" and r.score >= 75 and not r.blockers


def test_sdvosb_set_aside_blocks_general_small_business_but_not_sdvosb_firm():
    apex = rank_one(LED, APEX, NOW)
    assert [b.code for b in apex.blockers] == ["set_aside"] and apex.tier == "poor_fit"
    bright = rank_one(LED, BRIGHTGRID, NOW)
    assert not bright.blockers and bright.tier == "strong_fit"


def test_sdvosb_firm_is_eligible_for_small_business_set_aside():
    assert not [b for b in rank_one(SOFTENER, BRIGHTGRID, NOW).blockers if b.code == "set_aside"]


def test_value_over_bonding_is_a_blocker_even_with_high_score():
    big = SOFTENER.model_copy(update={"estimated_value_usd": 2_000_000})
    r = rank_one(big, APEX, NOW)
    assert "over_bonding" in [b.code for b in r.blockers] and r.tier == "poor_fit"


def test_unknown_value_is_neutral_not_blocked():
    r = rank_one(SOFTENER.model_copy(update={"estimated_value_usd": None}), APEX, NOW)
    assert not r.blockers and any("value not stated" in x for x in r.risks)


def test_passed_deadline_is_a_blocker():
    r = rank_one(SOFTENER.model_copy(update={"response_deadline": NOW - timedelta(days=2)}), APEX, NOW)
    assert "deadline_passed" in [b.code for b in r.blockers] and r.tier == "poor_fit"


@pytest.mark.parametrize("score,tier", [(49, "poor_fit"), (50, "borderline"), (74, "borderline"), (75, "strong_fit")])
def test_tier_boundaries(score, tier):
    assert tier_for(score, []) == tier


def test_blocker_overrides_score():
    assert tier_for(100, [Blocker(code="set_aside", detail="x")]) == "poor_fit"


def test_naics_sector_match_scores_between_exact_and_mismatch():
    def naics_score(code):
        return rank_one(SOFTENER.model_copy(update={"naics_code": code}), APEX, NOW).sub_scores[0].score
    assert naics_score("238220") > naics_score("238290") > naics_score("541330")


def test_saved_profile_edit_reranks_without_restart(fresh_db):
    before = rank_one(LED, fresh_db.active_profile(), NOW)
    assert before.tier == "poor_fit"
    edited = CompanyProfile.model_validate(fresh_db.active_profile().model_dump() | {
        "certifications": ["sdvosb"], "service_regions": ["NATIONWIDE"],
        "primary_naics": [{"code": "238210", "label": "Electrical"}],
        "capabilities": ["LED lighting retrofit", "lighting controls"],
    })
    fresh_db.save_profile(edited)
    after = rank_one(LED, fresh_db.active_profile(), NOW)
    assert after.tier == "strong_fit" and after.score > before.score


def test_source_yields_split_highergov_by_federal_and_sled():
    hg_sled = opp("highergov:s1", source="highergov", source_type="sled", title="Fire hydrant replacement",
                  summary="fire hydrant systems", naics_code="237110", state="CA", data_origin="live_api")
    ys = {y.bucket: y for y in source_yields(rank([SOFTENER, LED, hg_sled], APEX, NOW))}
    assert set(ys) == {"sam_gov", "highergov_sled"}
    assert ys["sam_gov"].match_count == 2 and ys["sam_gov"].strong_fit_count == 1
    assert ys["highergov_sled"].origin == "live_api"


def test_sector_only_naics_with_no_scope_overlap_is_capped_at_poor_fit():
    r = rank_one(SOFTENER, BRIGHTGRID, NOW)
    assert r.score == 49 and r.tier == "poor_fit"


def test_cap_does_not_apply_to_exact_naics_match():
    sparse = SOFTENER.model_copy(update={"title": "Building 12 work", "summary": ""})
    assert rank_one(sparse, APEX, NOW).tier != "poor_fit"
