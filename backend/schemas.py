from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, conint, constr

SourceId = Literal["sam_gov", "highergov"]
SourceType = Literal["o", "k", "p", "r", "sled"]
SetAside = Literal["none", "small_business", "sdvosb", "8a", "wosb", "hubzone"]
Origin = Literal["live_api", "cached_snapshot"]
Tier = Literal["strong_fit", "borderline", "poor_fit"]
YieldBucket = Literal["sam_gov", "highergov_federal", "highergov_sled"]


class NaicsCode(BaseModel):
    code: constr(pattern=r"^\d{6}$")
    label: str


class PastProject(BaseModel):
    client: str
    scope: str
    value_usd: conint(ge=0)
    outcome: str


class CompanyProfile(BaseModel):
    id: str
    company_name: str
    about_summary: str
    primary_naics: list[NaicsCode]
    secondary_naics: list[NaicsCode] = []
    capabilities: list[str]
    service_regions: list[str]
    certifications: list[SetAside]
    bonding_capacity_usd: conint(ge=0)
    max_project_value_usd: conint(ge=0)
    crew_size: conint(ge=0)
    key_equipment_or_licenses: list[str] = []
    past_performance: list[PastProject] = Field(default_factory=list, max_length=4)
    updated_at: datetime | None = None


class Attachment(BaseModel):
    name: str
    url: HttpUrl | None = None


class Opportunity(BaseModel):
    id: str
    source: SourceId
    source_type: SourceType
    solicitation_number: str | None = None
    title: str
    agency: str
    notice_type: str
    naics_code: str | None = None
    set_aside: SetAside = "none"
    state: str | None = None
    posted_date: date
    response_deadline: datetime | None = None
    estimated_value_usd: int | None = None
    summary: str = ""
    ui_url: HttpUrl | None = None
    attachments: list[Attachment] = []
    data_origin: Origin
    rfp_ref: str | None = None


class SubScore(BaseModel):
    name: Literal["naics", "capability", "geo_capacity"]
    score: int
    max: int
    reasons: list[str]


class Blocker(BaseModel):
    code: Literal["set_aside", "deadline_passed", "over_bonding"]
    detail: str


class RankedOpportunity(BaseModel):
    opportunity: Opportunity
    score: conint(ge=0, le=100)
    sub_scores: list[SubScore]
    blockers: list[Blocker]
    risks: list[str]
    tier: Tier
    days_remaining: int | None


class SourceYield(BaseModel):
    bucket: YieldBucket
    origin: Origin
    match_count: int
    avg_score: float
    strong_fit_count: int


class SearchResult(BaseModel):
    results: list[RankedOpportunity]
    yields: list[SourceYield]
    profile_id: str


class Citation(BaseModel):
    quote: str
    page: int | None = None
    section_ref: str | None = None
    verified: bool = False


class ProposalSection(BaseModel):
    key: str
    title: str
    page_limit: int | None = None
    is_mandatory: bool = True
    citation: Citation
    include: bool = True


class EvalCriterion(BaseModel):
    name: str
    weight_or_order: str | None = None
    method: Literal["lpta", "best_value", "unknown"] = "unknown"
    citation: Citation


class Requirement(BaseModel):
    id: str
    text: str
    citation: Citation


class RFPCriteriaPlan(BaseModel):
    opportunity_id: str
    document_name: str
    extraction_mode: Literal["llm", "heuristic"]
    parser: Literal["reducto", "bolt_vl", "local", "bundled_text"]
    required_proposal_sections: list[ProposalSection]
    evaluation_criteria: list[EvalCriterion]
    mandatory_requirements: list[Requirement]
    missing_or_ambiguous_items: list[str]
    custom_instructions: str = ""


class TraceRow(BaseModel):
    criterion: str
    section_key: str
    evidence: list[str]
    status: Literal["covered", "needs_input"]


class DraftSection(BaseModel):
    key: str
    title: str
    markdown: str
    needs_input: list[str]


class ProposalDraft(BaseModel):
    id: str
    opportunity_id: str
    profile_id: str
    plan: RFPCriteriaPlan
    sections: list[DraftSection]
    compliance: list[TraceRow]
    generation_mode: Literal["llm", "template"]
    revision: int = 1
    updated_at: datetime
