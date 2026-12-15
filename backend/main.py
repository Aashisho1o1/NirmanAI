import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query

from backend import db
from backend.connectors.base import SearchQuery, apply_filters, dedupe
from backend.connectors.highergov import HigherGovConnector
from backend.connectors.sam_gov import SamGovConnector
from backend.engine.ranker import rank, source_yields
from backend.schemas import CompanyProfile, RankedOpportunity, SearchResult, SetAside, SourceId, SourceType


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    yield


app = FastAPI(title="NirmanAI", lifespan=lifespan)
CONNECTORS = {"sam_gov": SamGovConnector, "highergov": HigherGovConnector}


@app.get("/api/health")
def health():
    keys = ("SAM_API_KEY", "HIGHERGOV_API_KEY", "REDUCTO_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY")
    return {"status": "ok", "configured": {k: bool(os.environ.get(k)) for k in keys}}


@app.get("/api/profiles")
def list_profiles() -> list[CompanyProfile]:
    return db.list_profiles()


@app.get("/api/profiles/active")
def get_active() -> CompanyProfile:
    return db.active_profile()


@app.put("/api/profiles/active/{profile_id}")
def set_active(profile_id: str) -> CompanyProfile:
    return db.set_active_profile(profile_id) or _missing("profile")


@app.get("/api/profiles/active/autofill")
def autofill() -> dict:
    p = db.active_profile()
    regions = [r for r in p.service_regions if r.upper() != "NATIONWIDE"]
    return {
        "naics": [n.code for n in p.primary_naics + p.secondary_naics],
        "state": regions[0] if len(regions) == 1 else None,
        "regions": p.service_regions,
        "q": ", ".join(p.capabilities),
    }


@app.get("/api/profiles/{profile_id}")
def get_profile(profile_id: str) -> CompanyProfile:
    return db.get_profile(profile_id) or _missing("profile")


@app.put("/api/profiles/{profile_id}")
def save_profile(profile_id: str, profile: CompanyProfile) -> CompanyProfile:
    if profile.id != profile_id:
        raise HTTPException(422, "Body id does not match path")
    return db.save_profile(profile)


def _search(query: SearchQuery) -> SearchResult:
    profile = db.active_profile()
    raw = [o for s in query.sources for o in CONNECTORS[s]().fetch(query)]
    ranked_all = rank(apply_filters(raw, query), profile)
    kept = {o.id for o in dedupe([r.opportunity for r in ranked_all])}
    return SearchResult(
        results=[r for r in ranked_all if r.opportunity.id in kept],
        yields=source_yields(ranked_all),
        profile_id=profile.id,
    )


@app.get("/api/opportunities/search")
def search(
    sources: Annotated[list[SourceId], Query()] = ["sam_gov", "highergov"],
    types: Annotated[list[SourceType], Query()] = ["o", "k", "p", "r", "sled"],
    q: str = "",
    naics: Annotated[list[str], Query()] = [],
    set_aside: SetAside | None = None,
    state: str | None = None,
    min_value: int | None = None,
    max_value: int | None = None,
) -> SearchResult:
    return _search(SearchQuery(sources=sources, types=types, q=q, naics=naics, set_aside=set_aside,
                               state=state, min_value=min_value, max_value=max_value))


@app.get("/api/opportunities/{opportunity_id}")
def get_opportunity(opportunity_id: str) -> RankedOpportunity:
    match = [r for r in _search(SearchQuery()).results if r.opportunity.id == opportunity_id]
    return match[0] if match else _missing("opportunity")


def _missing(what: str):
    raise HTTPException(404, f"{what} not found")
