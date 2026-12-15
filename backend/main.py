import os
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel

from backend import db
from backend.connectors.base import SearchQuery, apply_filters, dedupe
from backend.connectors.highergov import HigherGovConnector
from backend.connectors.sam_gov import SamGovConnector
from backend.engine.export import to_docx, to_markdown
from backend.engine.proposal_generator import apply_edit, generate
from backend.engine.ranker import rank, source_yields
from backend.engine.rfp_analyzer import analyze, verify_citations
from backend.llm import get_llm
from backend.parsers import load_bundled_rfp, parse_pdf
from backend.parsers.base import UnreadableDocument
from backend.schemas import (
    CompanyProfile, Opportunity, ProposalDraft, RankedOpportunity, RFPCriteriaPlan,
    SearchResult, SetAside, SourceId, SourceType,
)

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
DEFAULT_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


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


def _opportunity(opportunity_id: str) -> Opportunity:
    return get_opportunity(opportunity_id).opportunity


@app.post("/api/rfp/analyze")
async def analyze_rfp(opportunity_id: Annotated[str, Form()], file: Annotated[UploadFile | None, File()] = None) -> RFPCriteriaPlan:
    opp = _opportunity(opportunity_id)
    if file is not None:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "PDF is larger than 20 MB")
        if not data.startswith(b"%PDF"):
            raise HTTPException(415, "Upload must be a PDF file")
        name = Path(file.filename or "upload.pdf").name
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "upload.pdf"
            path.write_bytes(data)
            try:
                doc = parse_pdf(path, name)
            except UnreadableDocument as exc:
                raise HTTPException(422, str(exc)) from exc
    elif opp.rfp_ref:
        doc = load_bundled_rfp(opp.rfp_ref)
    else:
        raise HTTPException(404, "No RFP is on file for this opportunity. Upload the solicitation PDF.")
    db.save_rfp_doc(opp.id, doc)
    return analyze(doc, opp, get_llm())


@app.post("/api/proposals")
def create_proposal(plan: RFPCriteriaPlan) -> ProposalDraft:
    doc = db.get_rfp_doc(plan.opportunity_id) or _missing("analyzed RFP for this opportunity")
    plan = verify_citations(plan, doc)  # the plan came back from the browser: re-check every quote
    try:
        draft = generate(plan, db.active_profile(), _opportunity(plan.opportunity_id), get_llm(), datetime.now(timezone.utc))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return db.save_draft(draft)


@app.get("/api/proposals/{draft_id}")
def get_proposal(draft_id: str) -> ProposalDraft:
    return db.get_draft(draft_id) or _missing("proposal")


class SectionEdit(BaseModel):
    markdown: str


@app.patch("/api/proposals/{draft_id}/sections/{section_key}")
def edit_section(draft_id: str, section_key: str, edit: SectionEdit) -> ProposalDraft:
    draft = get_proposal(draft_id)
    try:
        return db.save_draft(apply_edit(draft, section_key, edit.markdown, datetime.now(timezone.utc)))
    except KeyError:
        _missing("section")


@app.get("/api/proposals/{draft_id}/export/{fmt}")
def export(draft_id: str, fmt: str):
    draft = get_proposal(draft_id)
    profile = db.get_profile(draft.profile_id) or _missing("profile")
    opp = _opportunity(draft.opportunity_id)
    filename = f"proposal-{draft.opportunity_id.split(':')[-1]}"
    if fmt == "md":
        return PlainTextResponse(to_markdown(draft, opp, profile), media_type="text/markdown",
                                 headers={"Content-Disposition": f'attachment; filename="{filename}.md"'})
    if fmt == "docx":
        return Response(to_docx(draft, opp, profile), media_type=DOCX_TYPE,
                        headers={"Content-Disposition": f'attachment; filename="{filename}.docx"'})
    _missing("export format")


def _missing(what: str):
    raise HTTPException(404, f"{what} not found")


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
def api_not_found(rest: str):
    _missing(f"/api/{rest}")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    """Serve built files from frontend/dist; any other path gets index.html so client routes reload."""
    dist = Path(os.environ.get("FRONTEND_DIST", DEFAULT_DIST)).resolve()
    target = (dist / path).resolve()
    if path and target.is_file() and target.is_relative_to(dist):
        return FileResponse(target)
    index = dist / "index.html"
    if not index.is_file():
        raise HTTPException(404, "Frontend not built. Run: cd frontend && npm run build")
    return FileResponse(index)
