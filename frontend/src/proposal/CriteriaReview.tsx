import { FilePen, RotateCcw, TriangleAlert } from "lucide-react";
import { Badge, Button, Notice, Panel, inputClass } from "../components/ui";
import { EXTRACTION_LABEL, METHOD_LABEL, PARSER_LABEL } from "../labels";
import type { RFPCriteriaPlan } from "../types";
import { CitationQuote } from "./CitationQuote";

type Props = {
  plan: RFPCriteriaPlan;
  onChange: (plan: RFPCriteriaPlan) => void;
  onGenerate: () => void;
  onRestart: () => void;
  generating: boolean;
  replacesDraft: boolean;
  error: string | null;
};

export function CriteriaReview({ plan, onChange, onGenerate, onRestart, generating, replacesDraft, error }: Props) {
  const included = plan.required_proposal_sections.filter((s) => s.include).length;
  const toggleSection = (key: string) =>
    onChange({
      ...plan,
      required_proposal_sections: plan.required_proposal_sections.map((s) => (s.key === key ? { ...s, include: !s.include } : s)),
    });

  return (
    <div className="space-y-5" data-testid="criteria-review">
      <dl className="flex flex-wrap gap-x-8 gap-y-2 rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm shadow-xs">
        <Fact label="Document">{plan.document_name}</Fact>
        <Fact label="Extraction" testId="extraction-mode">{EXTRACTION_LABEL[plan.extraction_mode]}</Fact>
        <Fact label="Parser" testId="parser">{PARSER_LABEL[plan.parser]}</Fact>
      </dl>

      <Panel title={`Required proposal sections (${included} of ${plan.required_proposal_sections.length} included)`}>
        {plan.required_proposal_sections.length === 0 ? (
          <p className="text-sm text-slate-600">The analyzer found no required sections in this RFP.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {plan.required_proposal_sections.map((s) => (
              <li key={s.key} data-testid="plan-section" className="flex items-start gap-3 py-3 first:pt-0 last:pb-0">
                <input
                  type="checkbox"
                  id={`section-${s.key}`}
                  data-testid="section-checkbox"
                  checked={s.include}
                  onChange={() => toggleSection(s.key)}
                  className="mt-0.5 size-4 shrink-0 accent-navy-800"
                />
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <label htmlFor={`section-${s.key}`} className={`text-sm font-medium ${s.include ? "text-slate-900" : "text-slate-400 line-through"}`}>
                      {s.title}
                    </label>
                    <span className="text-xs text-slate-500">{s.page_limit !== null ? `${s.page_limit}-page limit` : "No page limit stated"}</span>
                    {s.is_mandatory ? <Badge tone="navy">Mandatory</Badge> : <Badge>Optional</Badge>}
                  </div>
                  <CitationQuote citation={s.citation} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel title="Evaluation criteria">
        {plan.evaluation_criteria.length === 0 ? (
          <p className="text-sm text-slate-600">No evaluation criteria were found.</p>
        ) : (
          <table data-testid="evaluation-criteria" className="w-full text-left text-sm">
            <thead className="text-xs text-slate-500">
              <tr>
                <th className="pb-2 pr-4 font-medium">Criterion</th>
                <th className="pb-2 pr-4 font-medium">Weight or order</th>
                <th className="pb-2 font-medium">Method</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 align-top">
              {plan.evaluation_criteria.map((c) => (
                <tr key={c.name}>
                  <td className="py-2.5 pr-4">
                    <div className="font-medium text-slate-900">{c.name}</div>
                    <div className="mt-1"><CitationQuote citation={c.citation} /></div>
                  </td>
                  <td className="py-2.5 pr-4 text-slate-700">{c.weight_or_order ?? "Not stated"}</td>
                  <td className="whitespace-nowrap py-2.5 text-slate-700">{METHOD_LABEL[c.method]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>

      <Panel title={`Mandatory requirements (${plan.mandatory_requirements.length})`}>
        {plan.mandatory_requirements.length === 0 ? (
          <p className="text-sm text-slate-600">No mandatory requirements were found.</p>
        ) : (
          <ul className="divide-y divide-slate-100" data-testid="mandatory-requirements">
            {plan.mandatory_requirements.map((r) => (
              <li key={r.id} className="flex gap-3 py-2.5 first:pt-0 last:pb-0">
                <span className="w-9 shrink-0 font-mono text-xs leading-5 text-slate-500">{r.id}</span>
                <div className="min-w-0 space-y-1">
                  <p className="text-sm text-slate-800">{r.text}</p>
                  <CitationQuote citation={r.citation} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      {plan.missing_or_ambiguous_items.length > 0 && (
        <section data-testid="missing-items" className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3">
          <h2 className="flex items-center gap-1.5 text-sm font-semibold text-amber-900">
            <TriangleAlert className="size-4" aria-hidden />
            Missing or ambiguous in the RFP
          </h2>
          <ul className="mt-1.5 list-disc space-y-0.5 pl-5 text-sm text-amber-900">
            {plan.missing_or_ambiguous_items.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </section>
      )}

      <Panel title="Custom instructions">
        <textarea
          data-testid="custom-instructions"
          rows={3}
          value={plan.custom_instructions}
          onChange={(e) => onChange({ ...plan, custom_instructions: e.target.value })}
          placeholder="e.g. Lead with our NAS Fallon softener project. Keep the tone plain."
          className={inputClass}
        />
      </Panel>

      {error && <Notice tone="error" testId="generate-error">Draft not generated. {error}</Notice>}
      {replacesDraft && <Notice tone="warning">Generating again replaces the current draft, including your section edits.</Notice>}

      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant="primary"
          data-testid="generate-proposal"
          busy={generating}
          disabled={included === 0}
          onClick={onGenerate}
          icon={<FilePen className="size-4" aria-hidden />}
        >
          {generating ? "Generating draft…" : "Generate Proposal Draft"}
        </Button>
        <Button variant="ghost" disabled={generating} onClick={onRestart} icon={<RotateCcw className="size-4" aria-hidden />}>
          Choose a different RFP
        </Button>
        {included === 0 && <span className="text-sm text-rose-700">Include at least one section.</span>}
      </div>
    </div>
  );
}

function Fact({ label, testId, children }: { label: string; testId?: string; children: string }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd data-testid={testId} className="font-medium text-slate-900">{children}</dd>
    </div>
  );
}
