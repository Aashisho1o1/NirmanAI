import { Building2, ChevronRight } from "lucide-react";
import type { CompanyProfile } from "../types";
import { ProfileSwitcher } from "./ProfileSwitcher";

export const TABS = [
  { id: "profile", step: null, label: "About Us" },
  { id: "discover", step: 1, label: "Discover & Rank" },
  { id: "proposal", step: 2, label: "Pick & Propose" },
] as const;

export type Tab = (typeof TABS)[number]["id"];

export const isTab = (value: string): value is Tab => TABS.some((t) => t.id === value);

type Props = {
  tab: Tab;
  onTab: (tab: Tab) => void;
  profiles: CompanyProfile[];
  active: CompanyProfile;
  switchingTo: string | null;
  onSwitch: (id: string) => void;
};

export function Header({ tab, onTab, profiles, active, switchingTo, onSwitch }: Props) {
  return (
    <header className="sticky top-0 z-20">
      <div className="bg-navy-950 text-white">
        <div className="mx-auto flex h-12 max-w-[1440px] items-center justify-between gap-4 px-6">
          <span className="text-sm font-semibold tracking-wide">NirmanAI</span>
          <div className="flex min-w-0 items-center gap-3">
            <span data-testid="active-company" className="flex min-w-0 items-center gap-1.5 text-xs text-navy-100">
              <Building2 className="size-3.5 shrink-0" aria-hidden />
              <span className="shrink-0">Active company</span>
              <span className="truncate font-semibold text-white">{active.company_name}</span>
            </span>
            <ProfileSwitcher profiles={profiles} activeId={active.id} switchingTo={switchingTo} onSwitch={onSwitch} testId="profile-switcher" dark />
          </div>
        </div>
      </div>
      <nav aria-label="Workflow steps" className="border-b border-slate-200 bg-white">
        <ol className="mx-auto flex max-w-[1440px] items-center gap-1 px-6">
          {TABS.map((t, i) => {
            const current = t.id === tab;
            return (
              <li key={t.id} className="flex items-center gap-1">
                {i > 0 && <ChevronRight className="size-4 text-slate-300" aria-hidden />}
                <button
                  type="button"
                  data-testid={`tab-${t.id}`}
                  aria-current={current ? "step" : undefined}
                  onClick={() => onTab(t.id)}
                  className={`flex items-center gap-2 border-b-2 px-2 py-3 text-sm font-medium transition-colors ${
                    current ? "border-navy-800 text-navy-900" : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  {t.step !== null && (
                    <span className={`grid size-5 place-items-center rounded-full text-[11px] font-semibold ${current ? "bg-navy-800 text-white" : "bg-slate-200 text-slate-600"}`}>
                      {t.step}
                    </span>
                  )}
                  {t.label}
                </button>
              </li>
            );
          })}
        </ol>
      </nav>
    </header>
  );
}
