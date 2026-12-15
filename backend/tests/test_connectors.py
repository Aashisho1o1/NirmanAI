from datetime import date

import httpx
from fastapi.testclient import TestClient

from backend.connectors.base import SearchQuery, apply_filters, dedupe, load_fixture
from backend.connectors.highergov import HigherGovConnector
from backend.connectors.sam_gov import SamGovConnector

TODAY = date(2026, 12, 14)
SAM_RECORD = {
    "noticeId": "abc123", "title": "Water Softener Replacement", "solicitationNumber": "N1",
    "fullParentPathName": "DEPT OF DEFENSE.DEPT OF THE NAVY", "type": "Combined Synopsis/Solicitation",
    "naicsCode": "238220", "typeOfSetAside": "SDVOSBC", "postedDate": "2026-12-01",
    "responseDeadLine": "2027-01-10T17:00:00-05:00", "placeOfPerformance": {"state": {"code": "NV"}},
    "uiLink": "https://sam.gov/opp/abc123/view", "description": "https://api.sam.gov/desc/abc123",
    "resourceLinks": ["https://sam.gov/files/rfp.pdf"],
}


def sam_with(handler):
    calls = []

    def record(req):
        calls.append(req)
        return handler(req)
    return SamGovConnector(api_key="k", client=httpx.Client(transport=httpx.MockTransport(record)), today=TODAY), calls


def test_sam_sends_documented_params_and_maps_record(fresh_db):
    conn, calls = sam_with(lambda r: httpx.Response(200, json={"opportunitiesData": [SAM_RECORD, SAM_RECORD]}))
    opps = conn.fetch(SearchQuery(naics=["238220"], types=["o", "k"]))
    p = calls[0].url.params
    assert (p["postedFrom"], p["postedTo"], p["limit"], p["ptype"], p["ncode"]) == ("09/15/2026", "12/14/2026", "25", "k,o", "238220")
    assert len(opps) == 1
    o = opps[0]
    assert (o.source_type, o.set_aside, o.state, o.agency, o.data_origin) == ("k", "sdvosb", "NV", "Dept Of Defense", "live_api")
    assert o.summary == ""  # SAM description is a URL, not text


def test_sam_caches_responses_to_protect_daily_quota(fresh_db):
    conn, calls = sam_with(lambda r: httpx.Response(200, json={"opportunitiesData": [SAM_RECORD]}))
    conn.fetch(SearchQuery(naics=["238220"]))
    conn.fetch(SearchQuery(naics=["238220"], q="different keyword"))
    assert len(calls) == 1


def test_sam_caps_calls_per_search(fresh_db):
    conn, calls = sam_with(lambda r: httpx.Response(200, json={"opportunitiesData": []}))
    conn.fetch(SearchQuery(naics=["238220", "237110", "236220", "238210", "238290"]))
    assert len(calls) == 3


def test_sam_rate_limit_falls_back_to_labelled_snapshot(fresh_db):
    conn, _ = sam_with(lambda r: httpx.Response(429))
    opps = conn.fetch(SearchQuery())
    assert opps and all(o.data_origin == "cached_snapshot" for o in opps)


def test_no_keys_use_snapshots(fresh_db):
    for conn in (SamGovConnector(api_key="", today=TODAY), HigherGovConnector(api_key="", today=TODAY)):
        assert all(o.data_origin == "cached_snapshot" for o in conn.fetch(SearchQuery()))


def test_highergov_sends_confirmed_params_only(fresh_db):
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(200, json={"results": [{"opp_key": "x1", "source_id": "S1", "title": "Hydrant", "pop_state": "CA"}]})
    conn = HigherGovConnector(api_key="k", client=httpx.Client(transport=httpx.MockTransport(handler)), today=TODAY)
    opps = conn.fetch(SearchQuery(types=["sled"]))
    assert dict(calls[0].url.params) == {"source_type": "sled", "captured_date": "2026-11-14", "page_size": "25", "api_key": "k"}
    assert opps[0].source_type == "sled" and opps[0].data_origin == "live_api"


def test_fixture_dates_are_relative_so_snapshot_never_goes_stale():
    opps = load_fixture("sam_gov.json", TODAY)
    assert sum(o.response_deadline.date() < TODAY for o in opps) == 1  # one deliberately expired notice


def test_keyword_phrases_are_ored_and_words_anded():
    opps = load_fixture("sam_gov.json", TODAY)
    titles = {o.title for o in apply_filters(opps, SearchQuery(q="water softener, chiller"))}
    assert any("Softener" in t for t in titles) and any("Chiller" in t for t in titles) and len(titles) == 2


def test_dedupe_prefers_sam_for_same_solicitation():
    opps = load_fixture("sam_gov.json", TODAY) + load_fixture("highergov.json", TODAY)
    ids = {o.id for o in dedupe(opps)}
    assert "sam_gov:a1f3" in ids and "highergov:hgf-01" not in ids


def test_search_endpoint_ranks_for_active_profile_and_reports_yields(fresh_db, monkeypatch):
    monkeypatch.delenv("SAM_API_KEY", raising=False)
    monkeypatch.delenv("HIGHERGOV_API_KEY", raising=False)
    from backend.main import app
    with TestClient(app) as client:
        apex = client.get("/api/opportunities/search").json()
        assert apex["profile_id"] == "apex"
        assert apex["results"][0]["tier"] == "strong_fit"
        assert {y["bucket"] for y in apex["yields"]} == {"sam_gov", "highergov_federal", "highergov_sled"}
        assert sum(y["match_count"] for y in apex["yields"]) == len(apex["results"]) + 1  # one cross-source duplicate

        client.put("/api/profiles/active/brightgrid")
        bright = client.get("/api/opportunities/search", params={"types": ["o", "k"]}).json()
        top = bright["results"][0]["opportunity"]
        assert top["naics_code"] == "238210" and all(r["opportunity"]["source_type"] in ("o", "k") for r in bright["results"])
