// Mirrors backend/schemas.py. Change both together.

export const SOURCE_IDS = ["sam_gov", "highergov"] as const;
export type SourceId = (typeof SOURCE_IDS)[number];

export const SOURCE_TYPES = ["o", "k", "p", "r", "sled"] as const;
export type SourceType = (typeof SOURCE_TYPES)[number];

export const SET_ASIDES = ["none", "small_business", "sdvosb", "8a", "wosb", "hubzone"] as const;
export type SetAside = (typeof SET_ASIDES)[number];

export type Origin = "live_api" | "cached_snapshot";
export type Tier = "strong_fit" | "borderline" | "poor_fit";
export type YieldBucket = "sam_gov" | "highergov_federal" | "highergov_sled";

/** ISO 8601 date, YYYY-MM-DD. */
export type IsoDate = string;
/** ISO 8601 date-time with offset. */
export type IsoDateTime = string;

export interface NaicsCode {
  code: string;
  label: string;
}

export interface PastProject {
  client: string;
  scope: string;
  value_usd: number;
  outcome: string;
}

export interface CompanyProfile {
  id: string;
  company_name: string;
  about_summary: string;
  primary_naics: NaicsCode[];
  secondary_naics: NaicsCode[];
  capabilities: string[];
  service_regions: string[];
  certifications: SetAside[];
  bonding_capacity_usd: number;
  max_project_value_usd: number;
  crew_size: number;
  key_equipment_or_licenses: string[];
  past_performance: PastProject[];
  updated_at: IsoDateTime | null;
}

export interface Attachment {
  name: string;
  url: string | null;
}

export interface Opportunity {
  id: string;
  source: SourceId;
  source_type: SourceType;
  solicitation_number: string | null;
  title: string;
  agency: string;
  notice_type: string;
  naics_code: string | null;
  set_aside: SetAside;
  state: string | null;
  posted_date: IsoDate;
  response_deadline: IsoDateTime | null;
  estimated_value_usd: number | null;
  summary: string;
  ui_url: string | null;
  attachments: Attachment[];
  data_origin: Origin;
  rfp_ref: string | null;
}

export interface SubScore {
  name: "naics" | "capability" | "geo_capacity";
  score: number;
  max: number;
  reasons: string[];
}

export interface Blocker {
  code: "set_aside" | "deadline_passed" | "over_bonding";
  detail: string;
}

export interface RankedOpportunity {
  opportunity: Opportunity;
  score: number;
  sub_scores: SubScore[];
  blockers: Blocker[];
  risks: string[];
  tier: Tier;
  days_remaining: number | null;
}

export interface SourceYield {
  bucket: YieldBucket;
  origin: Origin;
  match_count: number;
  avg_score: number;
  strong_fit_count: number;
}

export interface SearchResult {
  results: RankedOpportunity[];
  yields: SourceYield[];
  profile_id: string;
}

export interface Citation {
  quote: string;
  page: number | null;
  section_ref: string | null;
  verified: boolean;
}

export interface ProposalSection {
  key: string;
  title: string;
  page_limit: number | null;
  is_mandatory: boolean;
  citation: Citation;
  include: boolean;
}

export interface EvalCriterion {
  name: string;
  weight_or_order: string | null;
  method: "lpta" | "best_value" | "unknown";
  citation: Citation;
}

export interface Requirement {
  id: string;
  text: string;
  citation: Citation;
}

export interface RFPCriteriaPlan {
  opportunity_id: string;
  document_name: string;
  extraction_mode: "llm" | "heuristic";
  parser: "reducto" | "bolt_vl" | "local" | "bundled_text";
  required_proposal_sections: ProposalSection[];
  evaluation_criteria: EvalCriterion[];
  mandatory_requirements: Requirement[];
  missing_or_ambiguous_items: string[];
  custom_instructions: string;
}

export interface TraceRow {
  criterion: string;
  /** Empty when no included section covers the criterion. */
  section_key: string;
  evidence: string[];
  status: "covered" | "needs_input";
}

export interface DraftSection {
  key: string;
  title: string;
  markdown: string;
  needs_input: string[];
}

export interface ProposalDraft {
  id: string;
  opportunity_id: string;
  profile_id: string;
  plan: RFPCriteriaPlan;
  sections: DraftSection[];
  compliance: TraceRow[];
  generation_mode: "llm" | "template";
  revision: number;
  updated_at: IsoDateTime;
}

// Request and response shapes defined in backend/main.py and backend/connectors/base.py.

export interface SearchQuery {
  sources: SourceId[];
  types: SourceType[];
  q: string;
  naics: string[];
  set_aside: SetAside | null;
  state: string | null;
  min_value: number | null;
  max_value: number | null;
}

export interface Autofill {
  naics: string[];
  state: string | null;
  regions: string[];
  q: string;
}

export type ExportFormat = "md" | "docx";
