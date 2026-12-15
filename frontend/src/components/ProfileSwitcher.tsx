import type { CompanyProfile } from "../types";

const shortName = (p: CompanyProfile) => p.company_name.split(" ")[0] || p.id;

type Props = {
  profiles: CompanyProfile[];
  activeId: string;
  switchingTo: string | null;
  onSwitch: (id: string) => void;
  testId: string;
  dark?: boolean;
};

export function ProfileSwitcher({ profiles, activeId, switchingTo, onSwitch, testId, dark = false }: Props) {
  const frame = dark ? "bg-navy-900 ring-navy-700" : "bg-slate-100 ring-slate-200";
  return (
    <div role="group" aria-label="Switch company profile" data-testid={testId} className={`inline-flex rounded-md p-0.5 ring-1 ${frame}`}>
      {profiles.map((p) => {
        const active = p.id === activeId;
        const tone = active
          ? dark ? "bg-white text-navy-950" : "bg-white text-slate-900 shadow-xs"
          : dark ? "text-navy-100 hover:text-white" : "text-slate-600 hover:text-slate-900";
        return (
          <button
            key={p.id}
            type="button"
            aria-pressed={active}
            disabled={switchingTo !== null}
            title={p.company_name}
            data-testid={`${testId}-${p.id}`}
            onClick={() => !active && onSwitch(p.id)}
            className={`rounded px-2.5 py-1 text-xs font-medium transition-colors disabled:cursor-wait ${tone}`}
          >
            {switchingTo === p.id ? "Switching…" : shortName(p)}
          </button>
        );
      })}
    </div>
  );
}
