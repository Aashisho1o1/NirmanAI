import type {
  Autofill, CompanyProfile, ExportFormat, ProposalDraft, RankedOpportunity, RFPCriteriaPlan,
  SearchQuery, SearchResult,
} from "./types";

/** A failed API call. `message` is the server's `detail` text when it sent one. */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function formatIssue(issue: unknown): string {
  if (!isRecord(issue)) return String(issue);
  const loc = Array.isArray(issue.loc) ? issue.loc.filter((part) => part !== "body").join(".") : "";
  return loc ? `${loc}: ${String(issue.msg)}` : String(issue.msg);
}

async function errorDetail(res: Response): Promise<string> {
  const fallback = `Request failed with ${res.status} ${res.statusText}`.trim();
  const body: unknown = await res.json().catch(() => null);
  if (!isRecord(body)) return fallback;
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail) && body.detail.length > 0) return body.detail.map(formatIssue).join("; ");
  return fallback;
}

async function send(path: string, init?: RequestInit): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(path, init);
  } catch {
    throw new ApiError(0, "Cannot reach the NirmanAI API. Check that the server is running.");
  }
  if (!res.ok) throw new ApiError(res.status, await errorDetail(res));
  return res;
}

// The API is ours and typed by pydantic, so a successful JSON body is trusted as T.
async function json<T>(path: string, init?: RequestInit): Promise<T> {
  return (await send(path, init)).json();
}

function jsonBody(method: string, body: unknown): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

const seg = encodeURIComponent;

export const getHealth = () =>
  json<{ status: string; configured: Record<string, boolean> }>("/api/health");

export const listProfiles = () => json<CompanyProfile[]>("/api/profiles");

export const getActiveProfile = () => json<CompanyProfile>("/api/profiles/active");

export const setActiveProfile = (id: string) =>
  json<CompanyProfile>(`/api/profiles/active/${seg(id)}`, { method: "PUT" });

export const getAutofill = () => json<Autofill>("/api/profiles/active/autofill");

export const getProfile = (id: string) => json<CompanyProfile>(`/api/profiles/${seg(id)}`);

export const saveProfile = (profile: CompanyProfile) =>
  json<CompanyProfile>(`/api/profiles/${seg(profile.id)}`, jsonBody("PUT", profile));

function searchParams(query: SearchQuery): URLSearchParams {
  const params = new URLSearchParams();
  for (const s of query.sources) params.append("sources", s);
  for (const t of query.types) params.append("types", t);
  for (const n of query.naics) params.append("naics", n);
  if (query.q.trim()) params.set("q", query.q.trim());
  if (query.set_aside) params.set("set_aside", query.set_aside);
  if (query.state) params.set("state", query.state);
  if (query.min_value !== null) params.set("min_value", String(query.min_value));
  if (query.max_value !== null) params.set("max_value", String(query.max_value));
  return params;
}

export const searchOpportunities = (query: SearchQuery) =>
  json<SearchResult>(`/api/opportunities/search?${searchParams(query)}`);

export const getOpportunity = (id: string) => json<RankedOpportunity>(`/api/opportunities/${seg(id)}`);

/** Without a file the server analyzes the bundled sample RFP for the opportunity. */
export function analyzeRfp({ opportunityId, file }: { opportunityId: string; file?: File }) {
  const form = new FormData();
  form.append("opportunity_id", opportunityId);
  if (file) form.append("file", file);
  return json<RFPCriteriaPlan>("/api/rfp/analyze", { method: "POST", body: form });
}

export const createProposal = (plan: RFPCriteriaPlan) =>
  json<ProposalDraft>("/api/proposals", jsonBody("POST", plan));

export const getProposal = (id: string) => json<ProposalDraft>(`/api/proposals/${seg(id)}`);

export const editSection = ({ draftId, sectionKey, markdown }: { draftId: string; sectionKey: string; markdown: string }) =>
  json<ProposalDraft>(`/api/proposals/${seg(draftId)}/sections/${seg(sectionKey)}`, jsonBody("PATCH", { markdown }));

export const exportUrl = (draftId: string, format: ExportFormat) =>
  `/api/proposals/${seg(draftId)}/export/${format}`;

export const fetchMarkdownExport = async (draftId: string) => (await send(exportUrl(draftId, "md"))).text();
