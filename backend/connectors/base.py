"""Connector protocol, shared query model, fixture loading and local filtering."""
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from backend.schemas import Opportunity, SetAside, SourceId, SourceType

FIXTURES = Path(__file__).parent / "fixtures"
CACHE_TTL_SECONDS = 6 * 3600


class SearchQuery(BaseModel):
    sources: list[SourceId] = ["sam_gov", "highergov"]
    types: list[SourceType] = ["o", "k", "p", "r", "sled"]
    q: str = ""
    naics: list[str] = []
    set_aside: SetAside | None = None
    state: str | None = None
    min_value: int | None = None
    max_value: int | None = None


class ProcurementConnector(Protocol):
    source: SourceId

    def fetch(self, query: SearchQuery) -> list[Opportunity]: ...


def load_fixture(name: str, today: date | None = None) -> list[Opportunity]:
    """Fixtures store dates as offsets from today so the snapshot never goes stale."""
    today = today or datetime.now(timezone.utc).date()
    out = []
    for raw in json.loads((FIXTURES / name).read_text()):
        posted_ago = raw.pop("posted_days_ago")
        due_in = raw.pop("due_in_days")
        out.append(Opportunity(
            **raw,
            posted_date=today - timedelta(days=posted_ago),
            response_deadline=datetime.combine(today + timedelta(days=due_in), time(17), tzinfo=timezone.utc),
            data_origin="cached_snapshot",
        ))
    return out


def _matches_keywords(opp: Opportunity, q: str) -> bool:
    """Comma-separated phrases are OR'd; words inside a phrase are AND'd."""
    phrases = [p.split() for p in q.lower().split(",") if p.strip()]
    if not phrases:
        return True
    text = f"{opp.title} {opp.summary} {opp.agency}".lower()
    return any(all(re.search(rf"\b{re.escape(w)}", text) for w in words) for words in phrases)


def apply_filters(opps: list[Opportunity], query: SearchQuery) -> list[Opportunity]:
    def keep(o: Opportunity) -> bool:
        if o.source not in query.sources or o.source_type not in query.types:
            return False
        if query.naics and (o.naics_code or "") not in query.naics:
            return False
        if query.set_aside and o.set_aside != query.set_aside:
            return False
        if query.state and (o.state or "").upper() != query.state.upper():
            return False
        if o.estimated_value_usd is not None:
            if query.min_value is not None and o.estimated_value_usd < query.min_value:
                return False
            if query.max_value is not None and o.estimated_value_usd > query.max_value:
                return False
        return _matches_keywords(o, query.q)
    return [o for o in opps if keep(o)]


def dedupe(opps: list[Opportunity]) -> list[Opportunity]:
    """Same solicitation from two sources collapses to one row; live data wins, then SAM.gov."""
    best: dict[str, Opportunity] = {}
    for o in opps:
        key = (o.solicitation_number or o.id).upper()
        cur = best.get(key)
        rank = (o.data_origin == "live_api", o.source == "sam_gov")
        if cur is None or rank > (cur.data_origin == "live_api", cur.source == "sam_gov"):
            best[key] = o
    return list(best.values())
