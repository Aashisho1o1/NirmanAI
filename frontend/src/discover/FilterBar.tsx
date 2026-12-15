import { RotateCcw, Search, Wand2 } from "lucide-react";
import type { ReactNode } from "react";
import { Button, Field, inputClass } from "../components/ui";
import { SET_ASIDE_LABEL, SOURCE_LABEL, SOURCE_TYPE_LABEL } from "../labels";
import { SET_ASIDES, SOURCE_IDS, SOURCE_TYPES } from "../types";
import { EMPTY_FILTERS, toggle, type FilterForm } from "./filters";

type Props = {
  form: FilterForm;
  onChange: (form: FilterForm) => void;
  onSearch: () => void;
  onAutofill: () => void;
  searching: boolean;
  autofilling: boolean;
  problem: string | null;
};

export function FilterBar({ form, onChange, onSearch, onAutofill, searching, autofilling, problem }: Props) {
  const set = <K extends keyof FilterForm>(key: K, value: FilterForm[K]) => onChange({ ...form, [key]: value });

  return (
    <form
      data-testid="filter-bar"
      onSubmit={(e) => {
        e.preventDefault();
        onSearch();
      }}
      className="space-y-4 rounded-lg border border-slate-200 bg-white p-4 shadow-xs"
    >
      <div className="flex flex-wrap gap-x-8 gap-y-3">
        <ChipGroup label="Sources" testId="filter-sources">
          {SOURCE_IDS.map((s) => (
            <Chip key={s} checked={form.sources.includes(s)} onToggle={() => set("sources", toggle(form.sources, s, SOURCE_IDS))} testId={`source-${s}`}>
              {SOURCE_LABEL[s]}
            </Chip>
          ))}
        </ChipGroup>
        <ChipGroup label="Notice types" testId="filter-types">
          {SOURCE_TYPES.map((t) => (
            <Chip key={t} checked={form.types.includes(t)} onToggle={() => set("types", toggle(form.types, t, SOURCE_TYPES))} testId={`type-${t}`}>
              {SOURCE_TYPE_LABEL[t]}
            </Chip>
          ))}
        </ChipGroup>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-6 xl:grid-cols-12">
        <Field label="Keywords" hint="Commas separate alternatives." className="col-span-2 md:col-span-6 xl:col-span-3">
          <input data-testid="filter-keywords" value={form.q} onChange={(e) => set("q", e.target.value)} placeholder="e.g. fire sprinkler, water softener" className={inputClass} />
        </Field>
        <Field label="NAICS" hint="One or more 6-digit codes." className="col-span-2 md:col-span-3 xl:col-span-2">
          <input data-testid="filter-naics" value={form.naics} onChange={(e) => set("naics", e.target.value)} placeholder="238220, 237110" className={`${inputClass} font-mono`} />
        </Field>
        <Field label="Set-aside" className="md:col-span-3 xl:col-span-2">
          <select data-testid="filter-set-aside" value={form.setAside} onChange={(e) => set("setAside", SET_ASIDES.find((s) => s === e.target.value) ?? "")} className={inputClass}>
            <option value="">Any</option>
            {SET_ASIDES.map((s) => <option key={s} value={s}>{SET_ASIDE_LABEL[s]}</option>)}
          </select>
        </Field>
        <Field label="State" className="md:col-span-2 xl:col-span-1">
          <input data-testid="filter-state" value={form.state} maxLength={2} onChange={(e) => set("state", e.target.value.toUpperCase())} placeholder="CA" className={`${inputClass} uppercase`} />
        </Field>
        <Field label="Min value (USD)" className="md:col-span-2 xl:col-span-2">
          <input data-testid="filter-min-value" type="number" min={0} value={form.minValue} onChange={(e) => set("minValue", e.target.value)} className={`${inputClass} tabular-nums`} />
        </Field>
        <Field label="Max value (USD)" className="md:col-span-2 xl:col-span-2">
          <input data-testid="filter-max-value" type="number" min={0} value={form.maxValue} onChange={(e) => set("maxValue", e.target.value)} className={`${inputClass} tabular-nums`} />
        </Field>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Button type="submit" variant="primary" data-testid="search-button" busy={searching} disabled={problem !== null} icon={<Search className="size-4" aria-hidden />}>
          Search
        </Button>
        <Button data-testid="autofill-button" busy={autofilling} onClick={onAutofill} icon={<Wand2 className="size-4" aria-hidden />}>
          Auto-fill from company profile
        </Button>
        <Button variant="ghost" data-testid="reset-filters" onClick={() => onChange(EMPTY_FILTERS)} icon={<RotateCcw className="size-4" aria-hidden />}>
          Clear filters
        </Button>
        {problem && <span className="text-sm text-rose-700">{problem}</span>}
      </div>
    </form>
  );
}

function ChipGroup({ label, testId, children }: { label: string; testId: string; children: ReactNode }) {
  return (
    <fieldset data-testid={testId}>
      <legend className="mb-1.5 text-xs font-medium text-slate-700">{label}</legend>
      <div className="flex flex-wrap gap-1.5">{children}</div>
    </fieldset>
  );
}

function Chip({ checked, onToggle, testId, children }: { checked: boolean; onToggle: () => void; testId: string; children: ReactNode }) {
  return (
    <label
      className={`flex cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium ring-1 ring-inset transition-colors ${
        checked ? "bg-navy-50 text-navy-900 ring-navy-600/40" : "bg-white text-slate-500 ring-slate-300 hover:text-slate-800"
      }`}
    >
      <input type="checkbox" data-testid={testId} checked={checked} onChange={onToggle} className="size-3.5 accent-navy-800" />
      {children}
    </label>
  );
}
