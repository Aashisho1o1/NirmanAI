import { ArrowRight, CalendarClock, ExternalLink, FileText, OctagonX, TriangleAlert, X } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { Badge, Button, OriginBadge, TierPill } from "../components/ui";
import { SET_ASIDE_LABEL, SOURCE_LABEL, SOURCE_TYPE_LABEL, SUBSCORE_LABEL, formatDateTime, formatUsd } from "../labels";
import type { RankedOpportunity } from "../types";

type Props = { ranked: RankedOpportunity; onClose: () => void; onPick: (r: RankedOpportunity) => void };

export function FitBreakdown({ ranked, onClose, onPick }: Props) {
  const o = ranked.opportunity;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <aside
      data-testid="fit-breakdown"
      aria-label="Fit breakdown"
      className="fixed inset-y-0 right-0 z-30 flex w-full max-w-md flex-col border-l border-slate-200 bg-white shadow-2xl"
    >
      <header className="flex items-start justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Fit breakdown</p>
          <h2 className="mt-0.5 text-base font-semibold leading-snug text-slate-900">{o.title}</h2>
          <p className="mt-0.5 text-sm text-slate-600">{o.agency}</p>
        </div>
        <Button variant="ghost" aria-label="Close fit breakdown" onClick={onClose} icon={<X className="size-4" aria-hidden />} />
      </header>

      <div className="flex-1 space-y-5 overflow-y-auto px-5 py-4">
        <div className="flex items-center gap-3">
          <span className="text-3xl font-semibold tabular-nums text-slate-900">{ranked.score}</span>
          <span className="text-sm text-slate-500">/ 100</span>
          <TierPill tier={ranked.tier} />
        </div>

        <Deadline ranked={ranked} />

        <section className="space-y-3" aria-label="Sub-scores">
          {ranked.sub_scores.map((s) => (
            <div key={s.name} data-testid={`subscore-${s.name}`}>
              <div className="flex items-baseline justify-between text-sm">
                <span className="font-medium text-slate-800">{SUBSCORE_LABEL[s.name]}</span>
                <span className="tabular-nums text-slate-600">{s.score} / {s.max}</span>
              </div>
              <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100" role="meter" aria-valuemin={0} aria-valuemax={s.max} aria-valuenow={s.score} aria-label={SUBSCORE_LABEL[s.name]}>
                <div className="h-full rounded-full bg-navy-700" style={{ width: `${s.max ? (100 * s.score) / s.max : 0}%` }} />
              </div>
              <ul className="mt-1.5 space-y-0.5 text-xs text-slate-600">
                {s.reasons.map((reason) => <li key={reason}>{reason}</li>)}
              </ul>
            </div>
          ))}
        </section>

        {ranked.blockers.length > 0 && (
          <section data-testid="blockers" className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2.5">
            <h3 className="flex items-center gap-1.5 text-sm font-semibold text-rose-800"><OctagonX className="size-4" aria-hidden />Blockers</h3>
            <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-rose-800">
              {ranked.blockers.map((b) => <li key={b.code}>{b.detail}</li>)}
            </ul>
          </section>
        )}

        {ranked.risks.length > 0 && (
          <section data-testid="risks" className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2.5">
            <h3 className="flex items-center gap-1.5 text-sm font-semibold text-amber-900"><TriangleAlert className="size-4" aria-hidden />Risks</h3>
            <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-amber-900">
              {ranked.risks.map((risk) => <li key={risk}>{risk}</li>)}
            </ul>
          </section>
        )}

        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
          <Fact label="Source">{SOURCE_LABEL[o.source]}</Fact>
          <Fact label="Notice type">{SOURCE_TYPE_LABEL[o.source_type]}</Fact>
          <Fact label="Solicitation">{o.solicitation_number ?? "Not stated"}</Fact>
          <Fact label="NAICS">{o.naics_code ?? "Not stated"}</Fact>
          <Fact label="Set-aside">{SET_ASIDE_LABEL[o.set_aside]}</Fact>
          <Fact label="Estimated value">{formatUsd(o.estimated_value_usd)}</Fact>
          <Fact label="Data">
            <OriginBadge origin={o.data_origin} />
          </Fact>
          <Fact label="RFP on file">
            {o.rfp_ref ? <Badge tone="navy"><FileText className="size-3" aria-hidden />Sample RFP (synthetic)</Badge> : "None, upload in Step 2"}
          </Fact>
        </dl>

        {o.summary && <p className="text-sm leading-relaxed text-slate-700">{o.summary}</p>}

        {o.data_origin === "live_api" && o.ui_url && (
          <a href={o.ui_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-navy-700 hover:underline">
            Open notice on {SOURCE_LABEL[o.source]}<ExternalLink className="size-3.5" aria-hidden />
          </a>
        )}
      </div>

      <footer className="border-t border-slate-200 px-5 py-3">
        <Button variant="primary" data-testid="pick-bid" className="w-full" onClick={() => onPick(ranked)} icon={<ArrowRight className="size-4" aria-hidden />}>
          Pick This Bid & Analyze RFP
        </Button>
      </footer>
    </aside>
  );
}

function Deadline({ ranked }: { ranked: RankedOpportunity }) {
  const due = ranked.opportunity.response_deadline;
  const days = ranked.days_remaining;
  const closed = days !== null && days < 0;
  const countdown = days === null ? "" : closed ? `Closed ${-days} days ago` : days === 0 ? "Due today" : `${days} days remaining`;
  return (
    <div data-testid="deadline" className={`flex items-center gap-2 rounded-md px-3 py-2 text-sm ${closed ? "bg-rose-50 text-rose-800" : "bg-slate-50 text-slate-700"}`}>
      <CalendarClock className="size-4 shrink-0" aria-hidden />
      {due ? (
        <span>
          <span className="font-semibold">{countdown}</span>
          <span className="text-slate-500"> · due {formatDateTime(due)}</span>
        </span>
      ) : (
        <span>No response deadline listed</span>
      )}
    </div>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="text-slate-800">{children}</dd>
    </div>
  );
}
