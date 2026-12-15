import { OriginBadge, TierPill } from "../components/ui";
import { SET_ASIDE_LABEL, SOURCE_TYPE_LABEL, formatDays, formatUsd } from "../labels";
import type { RankedOpportunity, Tier } from "../types";

const SCORE_TONE: Record<Tier, string> = { strong_fit: "text-emerald-700", borderline: "text-amber-700", poor_fit: "text-slate-500" };

const HEADERS = ["Score", "Tier", "Title", "Agency", "Notice type", "NAICS", "Set-aside", "State", "Days left", "Value", "Origin"];

type Props = { rows: RankedOpportunity[]; selectedId: string | null; onSelect: (id: string) => void };

export function ResultsTable({ rows, selectedId, onSelect }: Props) {
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-xs">
      <table data-testid="results-table" className="w-full min-w-[1100px] text-left text-sm">
        <thead className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-600">
          <tr>
            {HEADERS.map((h) => (
              <th key={h} scope="col" className={`whitespace-nowrap px-3 py-2 font-medium ${h === "Value" || h === "Days left" ? "text-right" : ""}`}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((r) => {
            const o = r.opportunity;
            const selected = o.id === selectedId;
            return (
              <tr
                key={o.id}
                data-testid="result-row"
                data-opportunity-id={o.id}
                aria-selected={selected}
                tabIndex={0}
                onClick={() => onSelect(o.id)}
                onKeyDown={(e) => {
                  if (e.key !== "Enter" && e.key !== " ") return;
                  e.preventDefault();
                  onSelect(o.id);
                }}
                className={`cursor-pointer align-top outline-none transition-colors focus-visible:bg-navy-50 ${selected ? "bg-navy-50 shadow-[inset_3px_0_0_var(--color-navy-800)]" : "hover:bg-slate-50"}`}
              >
                <td className={`px-3 py-2.5 text-base font-semibold tabular-nums ${SCORE_TONE[r.tier]}`}>{r.score}</td>
                <td className="px-3 py-2.5"><TierPill tier={r.tier} /></td>
                <td className="max-w-80 px-3 py-2.5">
                  <div className="font-medium text-slate-900">{o.title}</div>
                  {o.solicitation_number && <div className="font-mono text-xs text-slate-500">{o.solicitation_number}</div>}
                </td>
                <td className="max-w-56 px-3 py-2.5 text-slate-700">{o.agency}</td>
                <td className="px-3 py-2.5 text-slate-700">{SOURCE_TYPE_LABEL[o.source_type]}</td>
                <td className="px-3 py-2.5 tabular-nums text-slate-700">{o.naics_code ?? "None"}</td>
                <td className="whitespace-nowrap px-3 py-2.5 text-slate-700">{SET_ASIDE_LABEL[o.set_aside]}</td>
                <td className="whitespace-nowrap px-3 py-2.5 text-slate-700">{o.state ?? "Not stated"}</td>
                <td className={`whitespace-nowrap px-3 py-2.5 text-right tabular-nums ${r.days_remaining !== null && r.days_remaining < 7 ? "font-medium text-rose-700" : "text-slate-700"}`}>
                  {formatDays(r.days_remaining)}
                </td>
                <td className="whitespace-nowrap px-3 py-2.5 text-right tabular-nums text-slate-700">{formatUsd(o.estimated_value_usd)}</td>
                <td className="px-3 py-2.5"><OriginBadge origin={o.data_origin} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
