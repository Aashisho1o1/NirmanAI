import { CheckCircle2, Save } from "lucide-react";
import { useState } from "react";
import { saveProfile } from "../api";
import { ProfileSwitcher } from "../components/ProfileSwitcher";
import { TagInput } from "../components/TagInput";
import { Button, Field, Notice, Panel, errorMessage, inputClass } from "../components/ui";
import { SET_ASIDE_LABEL, formatDateTime, formatUsd } from "../labels";
import { SET_ASIDES, type CompanyProfile, type SetAside } from "../types";
import { NaicsRows, isNaicsCode } from "./NaicsRows";
import { NumberInput } from "./NumberInput";
import { PastPerformanceRows } from "./PastPerformanceRows";

const CERTIFICATIONS = SET_ASIDES.filter((s): s is Exclude<SetAside, "none"> => s !== "none");

type SaveState = { kind: "idle" } | { kind: "saving" } | { kind: "error"; message: string };

type Props = {
  profile: CompanyProfile;
  profiles: CompanyProfile[];
  switchingTo: string | null;
  onSwitch: (id: string) => void;
  onSaved: (profile: CompanyProfile) => void;
};

/** Keyed on profile id and updated_at by the parent, so a save or switch resets the form. */
export function ProfilePage({ profile, profiles, switchingTo, onSwitch, onSaved }: Props) {
  const [form, setForm] = useState(profile);
  const [save, setSave] = useState<SaveState>({ kind: "idle" });

  const set = <K extends keyof CompanyProfile>(key: K, value: CompanyProfile[K]) => setForm((f) => ({ ...f, [key]: value }));
  const dirty = JSON.stringify(form) !== JSON.stringify(profile);
  const badNaics = [...form.primary_naics, ...form.secondary_naics].some((n) => !isNaicsCode(n.code));

  const toggleCert = (cert: SetAside) =>
    set("certifications", form.certifications.includes(cert) ? form.certifications.filter((c) => c !== cert) : [...form.certifications, cert]);

  const submit = async () => {
    setSave({ kind: "saving" });
    try {
      onSaved(await saveProfile(form));
    } catch (err) {
      setSave({ kind: "error", message: errorMessage(err) });
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">About Us</h1>
          <p className="text-sm text-slate-600">The company profile that ranks opportunities in Step 1 and grounds every claim in the proposal draft.</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-xs text-slate-500">Preset</span>
          <ProfileSwitcher profiles={profiles} activeId={profile.id} switchingTo={switchingTo} onSwitch={onSwitch} testId="preset-switcher" />
          <SavedStatus dirty={dirty} updatedAt={profile.updated_at} />
          <Button
            variant="primary"
            data-testid="save-profile"
            busy={save.kind === "saving"}
            disabled={!dirty || badNaics}
            onClick={submit}
            icon={<Save className="size-4" aria-hidden />}
          >
            Save profile
          </Button>
        </div>
      </div>

      {dirty && <p className="text-xs text-slate-500">Switching presets discards unsaved edits.</p>}
      {badNaics && <Notice tone="warning">Every NAICS code must be exactly 6 digits before you can save.</Notice>}
      {save.kind === "error" && <Notice tone="error" testId="save-error">Profile not saved. {save.message}</Notice>}

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Company">
          <div className="space-y-4">
            <Field label="Company name">
              <input data-testid="company-name" value={form.company_name} onChange={(e) => set("company_name", e.target.value)} className={inputClass} />
            </Field>
            <Field label="About summary">
              <textarea rows={4} value={form.about_summary} onChange={(e) => set("about_summary", e.target.value)} className={inputClass} />
            </Field>
          </div>
        </Panel>

        <Panel title="NAICS codes">
          <div className="space-y-5">
            <NaicsRows title="Primary NAICS" rows={form.primary_naics} onChange={(rows) => set("primary_naics", rows)} testId="primary-naics" />
            <NaicsRows title="Secondary NAICS" rows={form.secondary_naics} onChange={(rows) => set("secondary_naics", rows)} testId="secondary-naics" />
          </div>
        </Panel>

        <Panel title="Capabilities and coverage">
          <div className="space-y-4">
            <Field label="Capabilities" hint="Scope phrases matched against opportunity titles and summaries.">
              <TagInput label="Add capability" value={form.capabilities} onChange={(v) => set("capabilities", v)} placeholder="e.g. fire sprinkler retrofit" testId="capabilities-input" />
            </Field>
            <Field label="Service regions" hint="Two-letter state codes, or NATIONWIDE.">
              <TagInput label="Add service region" value={form.service_regions} onChange={(v) => set("service_regions", v)} placeholder="e.g. CA" testId="regions-input" />
            </Field>
            <Field label="Key equipment or licenses">
              <TagInput label="Add equipment or license" value={form.key_equipment_or_licenses} onChange={(v) => set("key_equipment_or_licenses", v)} placeholder="e.g. CA C-16 Fire Protection" testId="licenses-input" />
            </Field>
          </div>
        </Panel>

        <Panel title="Certifications and capacity">
          <div className="space-y-4">
            <fieldset data-testid="certifications">
              <legend className="mb-1.5 text-xs font-medium text-slate-700">Certifications</legend>
              <div className="flex flex-wrap gap-x-5 gap-y-2">
                {CERTIFICATIONS.map((cert) => (
                  <label key={cert} className="flex items-center gap-2 text-sm text-slate-800">
                    <input
                      type="checkbox"
                      data-testid={`cert-${cert}`}
                      checked={form.certifications.includes(cert)}
                      onChange={() => toggleCert(cert)}
                      className="size-4 rounded border-slate-300 accent-navy-800"
                    />
                    {SET_ASIDE_LABEL[cert]}
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="grid grid-cols-3 gap-3">
              <Field label="Bonding capacity (USD)" hint={formatUsd(form.bonding_capacity_usd)}>
                <NumberInput testId="bonding-capacity" value={form.bonding_capacity_usd} onChange={(v) => set("bonding_capacity_usd", v)} />
              </Field>
              <Field label="Max project value (USD)" hint={formatUsd(form.max_project_value_usd)}>
                <NumberInput testId="max-project-value" value={form.max_project_value_usd} onChange={(v) => set("max_project_value_usd", v)} />
              </Field>
              <Field label="Crew size">
                <NumberInput testId="crew-size" value={form.crew_size} onChange={(v) => set("crew_size", v)} />
              </Field>
            </div>
          </div>
        </Panel>
      </div>

      <Panel title="Past performance">
        <PastPerformanceRows rows={form.past_performance} onChange={(rows) => set("past_performance", rows)} />
      </Panel>
    </div>
  );
}

function SavedStatus({ dirty, updatedAt }: { dirty: boolean; updatedAt: string | null }) {
  if (dirty) return <span data-testid="save-status" className="text-xs font-medium text-amber-700">Unsaved changes</span>;
  if (!updatedAt) return <span data-testid="save-status" className="text-xs text-slate-500">Preset values, not edited</span>;
  return (
    <span data-testid="save-status" className="flex items-center gap-1 text-xs text-emerald-700">
      <CheckCircle2 className="size-3.5" aria-hidden />
      Saved {formatDateTime(updatedAt)}
    </span>
  );
}
