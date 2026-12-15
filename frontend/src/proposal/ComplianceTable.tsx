import { Badge } from "../components/ui";
import type { DraftSection, TraceRow } from "../types";

export function ComplianceTable({ rows, sections }: { rows: TraceRow[]; sections: DraftSection[] }) {
  const titles = new Map(sections.map((s) => [s.key, s.title]));
  const covered = rows.filter((r) => r.status === "covered").length;

  return (
    <section aria-labelledby="compliance-heading" className="rounded-lg border border-slate-200 bg-white shadow-xs">
      <header className="flex items-center justify-between border-b border-slate-200 px-4 py-2.5">
        <h2 id="compliance-heading" className="scroll-mt-32 text-sm font-semibold text-slate-900">Compliance traceability</h2>
        <span className="text-xs text-slate-600">{covered} of {rows.length} covered</span>
      </header>
      <div className="overflow-x-auto">
        <table data-testid="compliance-table" className="w-full min-w-[720px] text-left text-sm">
          <thead className="bg-slate-50 text-xs text-slate-600">
            <tr>
              <th className="px-4 py-2 font-medium">Criterion</th>
              <th className="px-4 py-2 font-medium">Section</th>
              <th className="px-4 py-2 font-medium">Evidence from profile</th>
              <th className="px-4 py-2 font-medium">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 align-top">
            {rows.map((r, i) => {
              const title = titles.get(r.section_key);
              return (
                <tr key={i} data-testid="compliance-row">
                  <td className="max-w-md px-4 py-2.5 text-slate-800">{r.criterion}</td>
                  <td className={`px-4 py-2.5 ${title ? "text-slate-800" : "italic text-slate-500"}`}>{title ?? "No section (unchecked)"}</td>
                  <td className="px-4 py-2.5 text-xs text-slate-600">
                    {r.evidence.length === 0 ? "None" : (
                      <ul className="space-y-0.5">{r.evidence.map((e) => <li key={e}>{e}</li>)}</ul>
                    )}
                  </td>
                  <td className="px-4 py-2.5">
                    {r.status === "covered" ? <Badge tone="emerald" testId="status-pill">Covered</Badge> : <Badge tone="amber" testId="status-pill">Needs input</Badge>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
