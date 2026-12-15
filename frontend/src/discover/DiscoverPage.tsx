import { useCallback, useEffect, useState } from "react";
import { getAutofill, searchOpportunities } from "../api";
import { Loading, Notice, errorMessage } from "../components/ui";
import type { CompanyProfile, RankedOpportunity, SearchQuery, SearchResult } from "../types";
import { FilterBar } from "./FilterBar";
import { FitBreakdown } from "./FitBreakdown";
import { ResultsTable } from "./ResultsTable";
import { YieldBar } from "./YieldBar";
import { DEFAULT_QUERY, EMPTY_FILTERS, describeAutofill, toQuery, withAutofill } from "./filters";

type View =
  | { kind: "loading"; stale: SearchResult | null }
  | { kind: "ready"; result: SearchResult }
  | { kind: "error"; message: string };

type Fill = { kind: "idle" } | { kind: "busy" } | { kind: "done"; note: string } | { kind: "error"; message: string };

const lastResult = (v: View) => (v.kind === "ready" ? v.result : v.kind === "loading" ? v.stale : null);

type Props = { profile: CompanyProfile; onPick: (r: RankedOpportunity) => void };

export function DiscoverPage({ profile, onPick }: Props) {
  const [form, setForm] = useState(EMPTY_FILTERS);
  const [submitted, setSubmitted] = useState<SearchQuery>(DEFAULT_QUERY);
  const [view, setView] = useState<View>({ kind: "loading", stale: null });
  const [fill, setFill] = useState<Fill>({ kind: "idle" });
  const [selectedId, setSelectedId] = useState<string | null>(null);

  // Saving or switching the profile changes id or updated_at, which re-ranks the same query.
  useEffect(() => {
    let cancelled = false;
    setView((v) => ({ kind: "loading", stale: lastResult(v) }));
    searchOpportunities(submitted)
      .then((result) => !cancelled && setView({ kind: "ready", result }))
      .catch((err) => !cancelled && setView({ kind: "error", message: errorMessage(err) }));
    return () => {
      cancelled = true;
    };
  }, [submitted, profile.id, profile.updated_at]);

  const parsed = toQuery(form);
  const search = () => parsed.ok && setSubmitted(parsed.query);

  const autofill = async () => {
    setFill({ kind: "busy" });
    try {
      const values = await getAutofill();
      const next = withAutofill(form, values);
      setForm(next);
      const query = toQuery(next);
      if (query.ok) setSubmitted(query.query);
      setFill({ kind: "done", note: describeAutofill(values, profile.company_name) });
    } catch (err) {
      setFill({ kind: "error", message: errorMessage(err) });
    }
  };

  const close = useCallback(() => setSelectedId(null), []);
  const result = lastResult(view);
  const selected = result?.results.find((r) => r.opportunity.id === selectedId) ?? null;

  return (
    <div className={`space-y-5 ${selected ? "xl:pr-[28rem]" : ""}`}>
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Step 1 · Discover & Rank</h1>
        <p className="text-sm text-slate-600">Opportunities from SAM.gov and HigherGov, scored 0 to 100 against {profile.company_name}.</p>
      </div>

      <FilterBar
        form={form}
        onChange={setForm}
        onSearch={search}
        onAutofill={autofill}
        searching={view.kind === "loading"}
        autofilling={fill.kind === "busy"}
        problem={parsed.ok ? null : parsed.problem}
      />
      {fill.kind === "done" && <Notice tone="info" testId="autofill-note">{fill.note}</Notice>}
      {fill.kind === "error" && <Notice tone="error">Auto-fill failed. {fill.message}</Notice>}
      {view.kind === "error" && <Notice tone="error" testId="search-error">Search failed. {view.message}</Notice>}

      {result ? (
        <div className={`space-y-5 transition-opacity ${view.kind === "loading" ? "opacity-60" : ""}`} aria-busy={view.kind === "loading"}>
          <YieldBar yields={result.yields} />
          <section aria-labelledby="results-heading">
            <div className="mb-2 flex items-baseline justify-between">
              <h2 id="results-heading" className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                {result.results.length} {result.results.length === 1 ? "opportunity" : "opportunities"}
              </h2>
              <span className="text-xs text-slate-500">{view.kind === "loading" ? "Refreshing…" : "Select a row to see its fit breakdown."}</span>
            </div>
            {result.results.length > 0 ? (
              <ResultsTable rows={result.results} selectedId={selectedId} onSelect={setSelectedId} />
            ) : (
              <p data-testid="results-empty" className="rounded-lg border border-dashed border-slate-300 bg-white px-4 py-8 text-center text-sm text-slate-600">
                No opportunities match these filters. Clear keywords or widen the value range.
              </p>
            )}
          </section>
        </div>
      ) : (
        view.kind === "loading" && <Loading>Searching opportunities…</Loading>
      )}

      {selected && <FitBreakdown ranked={selected} onClose={close} onPick={onPick} />}
    </div>
  );
}
