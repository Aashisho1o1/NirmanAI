import { AlertTriangle, Info, Loader2, XCircle } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { ORIGIN_LABEL, TIER_LABEL } from "../labels";
import type { Origin, Tier } from "../types";

export const inputClass =
  "w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900 shadow-xs " +
  "placeholder:text-slate-400 focus:border-navy-600 focus:outline-none focus:ring-2 focus:ring-navy-100 " +
  "disabled:bg-slate-50 disabled:text-slate-500";

const BUTTON_VARIANT = {
  primary: "bg-navy-800 text-white hover:bg-navy-900 disabled:bg-slate-300 disabled:text-slate-500",
  secondary: "border border-slate-300 bg-white text-slate-800 hover:bg-slate-50 disabled:text-slate-400",
  ghost: "text-slate-600 hover:bg-slate-100 hover:text-slate-900 disabled:text-slate-300",
  danger: "text-rose-700 hover:bg-rose-50 disabled:text-slate-300",
} as const;

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: keyof typeof BUTTON_VARIANT;
  size?: "sm" | "md";
  busy?: boolean;
  icon?: ReactNode;
};

export function Button({ variant = "secondary", size = "md", busy = false, icon, children, className = "", disabled, ...rest }: ButtonProps) {
  const sizing = size === "sm" ? "h-7 px-2 text-xs gap-1" : "h-9 px-3.5 text-sm gap-1.5";
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || busy}
      className={`inline-flex shrink-0 items-center justify-center rounded-md font-medium transition-colors disabled:cursor-not-allowed ${sizing} ${BUTTON_VARIANT[variant]} ${className}`}
    >
      {busy ? <Loader2 className="size-4 animate-spin" aria-hidden /> : icon}
      {children}
    </button>
  );
}

const BADGE_TONE = {
  slate: "bg-slate-100 text-slate-700 ring-slate-300",
  navy: "bg-navy-50 text-navy-800 ring-navy-100",
  emerald: "bg-emerald-50 text-emerald-800 ring-emerald-300",
  amber: "bg-amber-50 text-amber-800 ring-amber-300",
  rose: "bg-rose-50 text-rose-800 ring-rose-300",
} as const;

export type Tone = keyof typeof BADGE_TONE;

export function Badge({ tone = "slate", children, testId }: { tone?: Tone; children: ReactNode; testId?: string }) {
  return (
    <span
      data-testid={testId}
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded px-1.5 py-0.5 text-xs font-medium ring-1 ring-inset ${BADGE_TONE[tone]}`}
    >
      {children}
    </span>
  );
}

const TIER_TONE: Record<Tier, Tone> = { strong_fit: "emerald", borderline: "amber", poor_fit: "rose" };

export function TierPill({ tier }: { tier: Tier }) {
  return <Badge tone={TIER_TONE[tier]} testId="tier-pill">{TIER_LABEL[tier]}</Badge>;
}

export function OriginBadge({ origin }: { origin: Origin }) {
  return <Badge tone={origin === "live_api" ? "emerald" : "slate"} testId="origin-badge">{ORIGIN_LABEL[origin]}</Badge>;
}

const NOTICE = {
  error: { icon: XCircle, className: "border-rose-200 bg-rose-50 text-rose-900" },
  warning: { icon: AlertTriangle, className: "border-amber-200 bg-amber-50 text-amber-900" },
  info: { icon: Info, className: "border-slate-200 bg-white text-slate-700" },
} as const;

export function Notice({ tone, children, testId }: { tone: keyof typeof NOTICE; children: ReactNode; testId?: string }) {
  const { icon: Icon, className } = NOTICE[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} data-testid={testId} className={`flex items-start gap-2 rounded-md border px-3 py-2 text-sm ${className}`}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function Loading({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-center gap-2 px-1 py-6 text-sm text-slate-600" role="status">
      <Loader2 className="size-4 animate-spin" aria-hidden />
      {children}
    </div>
  );
}

export function Panel({ title, actions, children, className = "" }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-lg border border-slate-200 bg-white shadow-xs ${className}`}>
      {(title || actions) && (
        <header className="flex items-center justify-between gap-3 border-b border-slate-200 px-4 py-2.5">
          <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Field({ label, hint, children, className = "" }: { label: string; hint?: string; children: ReactNode; className?: string }) {
  return (
    <label className={`block ${className}`}>
      <span className="mb-1 block text-xs font-medium text-slate-700">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

export const errorMessage = (err: unknown) => (err instanceof Error ? err.message : String(err));
