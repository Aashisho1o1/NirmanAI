import { OriginBadge } from "../components/ui";
import { BUCKET_LABEL } from "../labels";
import type { SourceYield } from "../types";

const byYield = (a: SourceYield, b: SourceYield) =>
  b.strong_fit_count - a.strong_fit_count || b.avg_score - a.avg_score || b.match_count - a.match_count;

/** Sources ranked by strong fits, then average score, then match count. */
export function YieldBar({ yields }: { yields: SourceYield[] }) {
  return (
    <section aria-labelledby="yield-heading" data-testid="yield-bar">
      <h2 id="yield-heading" className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Source ranking and yield</h2>
      {yields.length === 0 ? (
        <p className="rounded-lg border border-dashed border-slate-300 bg-white px-4 py-3 text-sm text-slate-500">No source returned a match for these filters.</p>
      ) : (
        <ol className="grid gap-3 md:grid-cols-3">
          {[...yields].sort(byYield).map((y, i) => (
            <li key={y.bucket} data-testid="yield-card" className="rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <span className="text-xs font-medium text-slate-400 tabular-nums">#{i + 1}</span>
                  {BUCKET_LABEL[y.bucket]}
                </span>
                <OriginBadge origin={y.origin} />
              </div>
              <dl className="mt-2 grid grid-cols-3 gap-2">
                <Metric label="Matches" value={y.match_count} />
                <Metric label="Avg score" value={y.avg_score.toFixed(1)} />
                <Metric label="Strong fits" value={y.strong_fit_count} />
              </dl>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div>
      <dt className="text-[11px] text-slate-500">{label}</dt>
      <dd className="text-lg font-semibold tabular-nums text-slate-900">{value}</dd>
    </div>
  );
}
