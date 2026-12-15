import { Plus, Trash2 } from "lucide-react";
import { Button, inputClass } from "../components/ui";
import type { NaicsCode } from "../types";

export const isNaicsCode = (code: string) => /^\d{6}$/.test(code);

type Props = { title: string; rows: NaicsCode[]; onChange: (rows: NaicsCode[]) => void; testId: string };

export function NaicsRows({ title, rows, onChange, testId }: Props) {
  const update = (i: number, patch: Partial<NaicsCode>) =>
    onChange(rows.map((row, j) => (j === i ? { ...row, ...patch } : row)));

  return (
    <fieldset data-testid={testId}>
      <legend className="mb-1.5 text-xs font-medium text-slate-700">{title}</legend>
      <div className="space-y-2">
        {rows.length === 0 && <p className="text-xs text-slate-500">None listed.</p>}
        {rows.map((row, i) => {
          const invalid = row.code !== "" && !isNaicsCode(row.code);
          return (
            <div key={i} className="flex items-start gap-2">
              <div className="w-28 shrink-0">
                <input
                  aria-label={`${title} code ${i + 1}`}
                  aria-invalid={invalid}
                  inputMode="numeric"
                  maxLength={6}
                  placeholder="238220"
                  value={row.code}
                  onChange={(e) => update(i, { code: e.target.value.replace(/\D/g, "") })}
                  className={`${inputClass} font-mono tabular-nums ${invalid ? "border-rose-400 focus:border-rose-500 focus:ring-rose-100" : ""}`}
                />
                {invalid && <span className="mt-0.5 block text-[11px] text-rose-700">6 digits</span>}
              </div>
              <input
                aria-label={`${title} label ${i + 1}`}
                placeholder="Industry description"
                value={row.label}
                onChange={(e) => update(i, { label: e.target.value })}
                className={inputClass}
              />
              <Button variant="danger" aria-label={`Remove ${title} row ${i + 1}`} onClick={() => onChange(rows.filter((_, j) => j !== i))} icon={<Trash2 className="size-4" aria-hidden />} />
            </div>
          );
        })}
        <Button size="sm" variant="ghost" icon={<Plus className="size-3.5" aria-hidden />} onClick={() => onChange([...rows, { code: "", label: "" }])}>
          Add NAICS code
        </Button>
      </div>
    </fieldset>
  );
}
