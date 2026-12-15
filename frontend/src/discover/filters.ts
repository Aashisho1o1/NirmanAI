import { SOURCE_IDS, SOURCE_TYPES, type Autofill, type SearchQuery, type SetAside, type SourceId, type SourceType } from "../types";

/** What the filter inputs hold. Text stays text until `toQuery` parses it. */
export type FilterForm = {
  sources: SourceId[];
  types: SourceType[];
  q: string;
  naics: string;
  setAside: SetAside | "";
  state: string;
  minValue: string;
  maxValue: string;
};

export const EMPTY_FILTERS: FilterForm = {
  sources: [...SOURCE_IDS],
  types: [...SOURCE_TYPES],
  q: "",
  naics: "",
  setAside: "",
  state: "",
  minValue: "",
  maxValue: "",
};

export const DEFAULT_QUERY: SearchQuery = {
  sources: [...SOURCE_IDS],
  types: [...SOURCE_TYPES],
  q: "",
  naics: [],
  set_aside: null,
  state: null,
  min_value: null,
  max_value: null,
};

const whole = (text: string) => {
  const n = Number(text);
  return text.trim() === "" || !Number.isFinite(n) ? null : Math.max(0, Math.trunc(n));
};

export type Parsed = { ok: true; query: SearchQuery } | { ok: false; problem: string };

export function toQuery(form: FilterForm): Parsed {
  if (form.sources.length === 0) return { ok: false, problem: "Select at least one source." };
  if (form.types.length === 0) return { ok: false, problem: "Select at least one notice type." };
  return {
    ok: true,
    query: {
      sources: form.sources,
      types: form.types,
      q: form.q.trim(),
      naics: form.naics.split(/[\s,]+/).filter(Boolean),
      set_aside: form.setAside || null,
      state: form.state.trim().toUpperCase() || null,
      min_value: whole(form.minValue),
      max_value: whole(form.maxValue),
    },
  };
}

export const withAutofill = (form: FilterForm, fill: Autofill): FilterForm => ({
  ...form,
  q: fill.q,
  naics: fill.naics.join(", "),
  state: fill.state ?? "",
});

export function describeAutofill(fill: Autofill, companyName: string): string {
  const keywords = fill.q.split(",").filter((k) => k.trim()).length;
  const state = fill.state ? `State set to ${fill.state}.` : `State left blank. Service regions: ${fill.regions.join(", ") || "none listed"}.`;
  return `Filled from ${companyName}: ${fill.naics.length} NAICS codes and ${keywords} capability keywords. ${state}`;
}

export function toggle<T>(list: readonly T[], item: T, order: readonly T[]): T[] {
  const next = list.includes(item) ? list.filter((x) => x !== item) : [...list, item];
  return order.filter((x) => next.includes(x));
}
