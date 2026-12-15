import logging
import os
from datetime import date, datetime, timedelta, timezone

import httpx

from backend import db
from backend.connectors.base import CACHE_TTL_SECONDS, SearchQuery, load_fixture
from backend.schemas import Opportunity, SetAside, SourceType

log = logging.getLogger(__name__)
URL = "https://api.sam.gov/opportunities/v2/search"
LOOKBACK_DAYS = 90
MAX_NAICS_CALLS = 3

SET_ASIDES: dict[str, SetAside] = {
    "SBA": "small_business", "SBP": "small_business",
    "SDVOSBC": "sdvosb", "SDVOSBS": "sdvosb",
    "8A": "8a", "8AN": "8a",
    "WOSB": "wosb", "WOSBSS": "wosb", "EDWOSB": "wosb", "EDWOSBSS": "wosb",
    "HZC": "hubzone", "HZS": "hubzone",
}
NOTICE_TYPES: dict[str, SourceType] = {
    "Solicitation": "o", "Combined Synopsis/Solicitation": "k",
    "Presolicitation": "p", "Sources Sought": "r",
}


def _date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def to_opportunity(rec: dict) -> Opportunity:
    pop = rec.get("placeOfPerformance") or {}
    description = rec.get("description") or ""
    award = rec.get("award") or {}
    amount = award.get("amount")
    return Opportunity(
        id=f"sam_gov:{rec['noticeId']}",
        source="sam_gov",
        source_type=NOTICE_TYPES.get(rec.get("type", ""), "o"),
        solicitation_number=rec.get("solicitationNumber"),
        title=rec.get("title", ""),
        agency=(rec.get("fullParentPathName") or "").split(".")[0].title() or "Unknown agency",
        notice_type=rec.get("type", ""),
        naics_code=rec.get("naicsCode"),
        set_aside=SET_ASIDES.get(rec.get("typeOfSetAside") or "", "none"),
        state=((pop.get("state") or {}).get("code")),
        posted_date=(_date(rec.get("postedDate")) or datetime.now(timezone.utc)).date(),
        response_deadline=_date(rec.get("responseDeadLine")),
        estimated_value_usd=int(float(amount)) if amount else None,
        summary="" if description.startswith("http") else description[:2000],
        ui_url=rec.get("uiLink"),
        attachments=[{"name": link.rsplit("/", 1)[-1], "url": link} for link in rec.get("resourceLinks") or []],
        data_origin="live_api",
    )


class SamGovConnector:
    source = "sam_gov"

    def __init__(self, api_key: str | None = None, client: httpx.Client | None = None, today: date | None = None):
        self.api_key = api_key if api_key is not None else os.environ.get("SAM_API_KEY", "")
        self.client = client or httpx.Client(timeout=20)
        self.today = today

    def fetch(self, query: SearchQuery) -> list[Opportunity]:
        ptypes = [t for t in query.types if t != "sled"]
        if not ptypes:
            return []
        if not self.api_key:
            return load_fixture("sam_gov.json", self.today)
        try:
            return self._live(query, ptypes)
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            log.warning("SAM.gov live call failed, using cached snapshot: %s", exc)
            return load_fixture("sam_gov.json", self.today)

    def _live(self, query: SearchQuery, ptypes: list[str]) -> list[Opportunity]:
        today = self.today or datetime.now(timezone.utc).date()
        base = {
            "postedFrom": (today - timedelta(days=LOOKBACK_DAYS)).strftime("%m/%d/%Y"),
            "postedTo": today.strftime("%m/%d/%Y"),
            "limit": 25,
            "ptype": ",".join(sorted(ptypes)),
        }
        records: dict[str, dict] = {}
        for ncode in query.naics[:MAX_NAICS_CALLS] or [None]:
            params = base | ({"ncode": ncode} if ncode else {})
            cache_key = "sam:" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
            body = db.cache_get(cache_key, CACHE_TTL_SECONDS)
            if body is None:
                resp = self.client.get(URL, params=params | {"api_key": self.api_key})
                resp.raise_for_status()
                body = resp.json()
                db.cache_put(cache_key, body)
            for rec in body.get("opportunitiesData") or []:
                records[rec["noticeId"]] = rec
        return [to_opportunity(r) for r in records.values()]
