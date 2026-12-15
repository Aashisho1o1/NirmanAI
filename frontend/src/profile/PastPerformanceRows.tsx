import { Plus, Trash2 } from "lucide-react";
import { Button, Field, inputClass } from "../components/ui";
import { formatUsd } from "../labels";
import type { PastProject } from "../types";
import { NumberInput } from "./NumberInput";

export const MAX_PAST_PROJECTS = 4;

type Props = { rows: PastProject[]; onChange: (rows: PastProject[]) => void };

export function PastPerformanceRows({ rows, onChange }: Props) {
  const update = (i: number, patch: Partial<PastProject>) =>
    onChange(rows.map((row, j) => (j === i ? { ...row, ...patch } : row)));
  const full = rows.length >= MAX_PAST_PROJECTS;

  return (
    <div data-testid="past-performance" className="space-y-3">
      {rows.length === 0 && <p className="text-sm text-slate-500">No past projects listed. Proposal sections that need them will be marked for human input.</p>}
      {rows.map((row, i) => (
        <div key={i} data-testid="past-project-row" className="grid grid-cols-12 gap-3 rounded-md border border-slate-200 bg-slate-50/60 p-3">
          <Field label="Client" className="col-span-12 md:col-span-4">
            <input value={row.client} onChange={(e) => update(i, { client: e.target.value })} className={inputClass} />
          </Field>
          <Field label="Contract value (USD)" hint={formatUsd(row.value_usd)} className="col-span-6 md:col-span-3">
            <NumberInput value={row.value_usd} onChange={(value_usd) => update(i, { value_usd })} />
          </Field>
          <Field label="Outcome" className="col-span-6 md:col-span-4">
            <input value={row.outcome} onChange={(e) => update(i, { outcome: e.target.value })} className={inputClass} />
          </Field>
          <div className="col-span-12 flex items-end justify-end md:col-span-1">
            <Button variant="danger" aria-label={`Remove project ${i + 1}`} onClick={() => onChange(rows.filter((_, j) => j !== i))} icon={<Trash2 className="size-4" aria-hidden />} />
          </div>
          <Field label="Scope" className="col-span-12">
            <input value={row.scope} onChange={(e) => update(i, { scope: e.target.value })} className={inputClass} />
          </Field>
        </div>
      ))}
      <div className="flex items-center gap-3">
        <Button
          size="sm"
          variant="secondary"
          disabled={full}
          data-testid="add-past-project"
          icon={<Plus className="size-3.5" aria-hidden />}
          onClick={() => onChange([...rows, { client: "", scope: "", value_usd: 0, outcome: "" }])}
        >
          Add project
        </Button>
        <span className="text-xs text-slate-500">{rows.length} of {MAX_PAST_PROJECTS} projects</span>
      </div>
    </div>
  );
}
