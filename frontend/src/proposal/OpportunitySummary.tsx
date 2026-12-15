import { ArrowLeft } from "lucide-react";
import { Button, OriginBadge, TierPill } from "../components/ui";
import { SET_ASIDE_LABEL, formatDays, formatUsd } from "../labels";
import type { RankedOpportunity } from "../types";

export function OpportunitySummary({ picked, onChangeBid }: { picked: RankedOpportunity; onChangeBid: () => void }) {
  const o = picked.opportunity;
  const facts = [
    o.agency,
    o.solicitation_number,
    o.naics_code && `NAICS ${o.naics_code}`,
    `Set-aside: ${SET_ASIDE_LABEL[o.set_aside]}`,
    o.state,
    formatUsd(o.estimated_value_usd),
    picked.days_remaining === null ? "No deadline" : `${formatDays(picked.days_remaining)} left`,
  ].filter(Boolean);

  return (
    <section data-testid="picked-opportunity" className="flex flex-wrap items-start justify-between gap-4 rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-xs">
      <div className="min-w-0">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Picked bid</p>
        <h2 className="text-base font-semibold text-slate-900">{o.title}</h2>
        <p className="mt-0.5 text-sm text-slate-600">{facts.join(" · ")}</p>
      </div>
      <div className="flex items-center gap-3">
        <span className="text-xl font-semibold tabular-nums text-slate-900">{picked.score}</span>
        <TierPill tier={picked.tier} />
        <OriginBadge origin={o.data_origin} />
        <Button size="sm" variant="ghost" data-testid="change-bid" onClick={onChangeBid} icon={<ArrowLeft className="size-3.5" aria-hidden />}>
          Change bid
        </Button>
      </div>
    </section>
  );
}
