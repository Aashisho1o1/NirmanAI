"""HigherGov opportunity connector.

Confirmed from docs.highergov.com: endpoint, api_key, source_type=sam, captured_date (YYYY-MM-DD),
page_size, and the document_path record field. Everything else in `to_opportunity`, plus
source_type=sled, is UNVERIFIED until checked against a real key; unmapped fields fall back to None.
"""
import logging
import os
from datetime import date, datetime, timedelta, timezone

import httpx

from backend import db
from backend.connectors.base import CACHE_TTL_SECONDS, SearchQuery, load_fixture
from backend.connectors.sam_gov import SET_ASIDES, _date
from backend.schemas import Opportunity

log = logging.getLogger(__name__)
URL = "https://www.highergov.com/api-external/opportunity/"
LOOKBACK_DAYS = 30
PAGE_SIZE = 25


def _nested(rec: dict, key: str, inner: str):
    value = rec.get(key)
    return value.get(inner) if isinstance(value, dict) else value


def to_opportunity(rec: dict, sled: bool) -> Opportunity:
    key = rec.get("opp_key") or rec.get("source_id")
    value = rec.get("val_est_high") or rec.get("val_est_low")
    return Opportunity(
        id=f"highergov:{key}",
        source="highergov",
        source_type="sled" if sled else "o",
        solicitation_number=rec.get("source_id"),
        title=rec.get("title") or "",
        agency=_nested(rec, "agency", "agency_name") or "Unknown agency",
        notice_type=rec.get("opp_type") if isinstance(rec.get("opp_type"), str) else ("SLED" if sled else "Solicitation"),
        naics_code=_nested(rec, "naics_code", "naics_code"),
        set_aside=SET_ASIDES.get(str(rec.get("set_aside") or "").upper(), "none"),
        state=rec.get("pop_state"),
        posted_date=(_date(rec.get("posted_date")) or datetime.now(timezone.utc)).date(),
        response_deadline=_date(rec.get("due_date")),
        estimated_value_usd=int(float(value)) if value else None,
        summary=(rec.get("ai_summary") or rec.get("description_text") or "")[:2000],
        ui_url=rec.get("path"),
        attachments=[{"name": "HigherGov documents", "url": None}] if rec.get("document_path") else [],
        data_origin="live_api",
    )


class HigherGovConnector:
    source = "highergov"

    def __init__(self, api_key: str | None = None, client: httpx.Client | None = None, today: date | None = None):
        self.api_key = api_key if api_key is not None else os.environ.get("HIGHERGOV_API_KEY", "")
        self.client = client or httpx.Client(timeout=20)
        self.today = today

    def fetch(self, query: SearchQuery) -> list[Opportunity]:
        wanted = []
        if set(query.types) - {"sled"}:
            wanted.append(("sam", False))
        if "sled" in query.types:
            wanted.append(("sled", True))
        if not self.api_key:
            return load_fixture("highergov.json", self.today)
        try:
            return [o for st, sled in wanted for o in self._live(st, sled)]
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            log.warning("HigherGov live call failed, using cached snapshot: %s", exc)
            return load_fixture("highergov.json", self.today)

    def _live(self, source_type: str, sled: bool) -> list[Opportunity]:
        today = self.today or datetime.now(timezone.utc).date()
        params = {
            "source_type": source_type,
            "captured_date": (today - timedelta(days=LOOKBACK_DAYS)).isoformat(),
            "page_size": PAGE_SIZE,
        }
        cache_key = "highergov:" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        body = db.cache_get(cache_key, CACHE_TTL_SECONDS)
        if body is None:
            resp = self.client.get(URL, params=params | {"api_key": self.api_key})
            resp.raise_for_status()
            body = resp.json()
            db.cache_put(cache_key, body)
        return [to_opportunity(r, sled) for r in body.get("results") or []]
