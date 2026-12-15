import type {
  EvalCriterion, Origin, ProposalDraft, RFPCriteriaPlan, SetAside, SourceId, SourceType, SubScore, Tier,
  YieldBucket,
} from "./types";

export const SOURCE_LABEL: Record<SourceId, string> = { sam_gov: "SAM.gov", highergov: "HigherGov" };

export const SOURCE_TYPE_LABEL: Record<SourceType, string> = {
  o: "Solicitation",
  k: "Combined Synopsis/Solicitation",
  p: "Presolicitation",
  r: "Sources Sought",
  sled: "State & Local",
};

export const SET_ASIDE_LABEL: Record<SetAside, string> = {
  none: "None",
  small_business: "Small Business",
  sdvosb: "SDVOSB",
  "8a": "8(a)",
  wosb: "WOSB",
  hubzone: "HUBZone",
};

// Bundled records are synthetic, so cached_snapshot is never presented as real data.
export const ORIGIN_LABEL: Record<Origin, string> = { live_api: "Live API", cached_snapshot: "Sample data" };

export const TIER_LABEL: Record<Tier, string> = {
  strong_fit: "Strong Fit (Bid)",
  borderline: "Borderline (Review)",
  poor_fit: "Poor Fit (Pass)",
};

export const BUCKET_LABEL: Record<YieldBucket, string> = {
  sam_gov: "SAM.gov",
  highergov_federal: "HigherGov Federal",
  highergov_sled: "HigherGov SLED",
};

export const SUBSCORE_LABEL: Record<SubScore["name"], string> = {
  naics: "NAICS match",
  capability: "Capability match",
  geo_capacity: "Geography, capacity and time",
};

export const METHOD_LABEL: Record<EvalCriterion["method"], string> = {
  lpta: "LPTA",
  best_value: "Best value",
  unknown: "Method not stated",
};

export const EXTRACTION_LABEL: Record<RFPCriteriaPlan["extraction_mode"], string> = {
  llm: "LLM",
  heuristic: "Heuristic (no LLM key set)",
};

export const PARSER_LABEL: Record<RFPCriteriaPlan["parser"], string> = {
  reducto: "Reducto",
  bolt_vl: "Bolt VL",
  local: "Local PDF parser",
  bundled_text: "Bundled sample text",
};

export const GENERATION_LABEL: Record<ProposalDraft["generation_mode"], string> = {
  llm: "LLM",
  template: "Template (no LLM key set)",
};

const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

export const formatUsd = (value: number | null) => (value === null ? "Not stated" : usd.format(value));

export function formatDays(days: number | null): string {
  if (days === null) return "No deadline";
  if (days < 0) return `Closed ${-days}d ago`;
  if (days === 0) return "Due today";
  return `${days}d`;
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-US", {
    month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short",
  });
}
