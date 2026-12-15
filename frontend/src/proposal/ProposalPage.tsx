import { useState } from "react";
import { analyzeRfp, createProposal } from "../api";
import { Loading, errorMessage } from "../components/ui";
import type { CompanyProfile, ProposalDraft, RankedOpportunity, RFPCriteriaPlan } from "../types";
import { CriteriaReview } from "./CriteriaReview";
import { DraftView } from "./DraftView";
import { OpportunitySummary } from "./OpportunitySummary";
import { RfpSourcePicker, type RfpSource } from "./RfpSourcePicker";

type Phase =
  | { kind: "idle"; error: string | null }
  | { kind: "analyzing"; source: RfpSource }
  | { kind: "review"; plan: RFPCriteriaPlan; error: string | null; replacesDraft: boolean }
  | { kind: "generating"; plan: RFPCriteriaPlan; replacesDraft: boolean }
  | { kind: "draft"; draft: ProposalDraft };

const STAGES = ["RFP source", "Review criteria", "Draft and export"] as const;
const STAGE_OF: Record<Phase["kind"], number> = { idle: 0, analyzing: 0, review: 1, generating: 1, draft: 2 };

type Props = { picked: RankedOpportunity; profile: CompanyProfile; onChangeBid: () => void };

/** Keyed on opportunity and profile by the parent, so a new pick starts at idle. */
export function ProposalPage({ picked, profile, onChangeBid }: Props) {
  const [phase, setPhase] = useState<Phase>({ kind: "idle", error: null });
  const opportunity = picked.opportunity;

  const analyze = async (source: RfpSource) => {
    setPhase({ kind: "analyzing", source });
    try {
      const plan = await analyzeRfp({ opportunityId: opportunity.id, file: source.kind === "upload" ? source.file : undefined });
      setPhase({ kind: "review", plan, error: null, replacesDraft: false });
    } catch (err) {
      setPhase({ kind: "idle", error: errorMessage(err) });
    }
  };

  const generate = async (plan: RFPCriteriaPlan, replacesDraft: boolean) => {
    setPhase({ kind: "generating", plan, replacesDraft });
    try {
      setPhase({ kind: "draft", draft: await createProposal(plan) });
    } catch (err) {
      setPhase({ kind: "review", plan, error: errorMessage(err), replacesDraft });
    }
  };

  const stage = STAGE_OF[phase.kind];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Step 2 · Pick & Propose</h1>
          <p className="text-sm text-slate-600">Extract the RFP's criteria, confirm them, then draft a proposal grounded in the {profile.company_name} profile.</p>
        </div>
        <ol className="flex items-center gap-4 text-xs" aria-label="Proposal progress" data-testid="proposal-phase" data-phase={phase.kind}>
          {STAGES.map((label, i) => (
            <li key={label} className={`flex items-center gap-1.5 ${i === stage ? "font-semibold text-navy-900" : i < stage ? "text-slate-600" : "text-slate-400"}`}>
              <span className={`grid size-5 place-items-center rounded-full text-[11px] ${i === stage ? "bg-navy-800 text-white" : i < stage ? "bg-slate-300 text-slate-700" : "bg-slate-200 text-slate-500"}`}>{i + 1}</span>
              {label}
            </li>
          ))}
        </ol>
      </div>

      <OpportunitySummary picked={picked} onChangeBid={onChangeBid} />

      {phase.kind === "idle" && <RfpSourcePicker opportunity={opportunity} onAnalyze={analyze} error={phase.error} />}
      {phase.kind === "analyzing" && (
        <Loading>
          Analyzing {phase.source.kind === "sample" ? "the sample RFP" : phase.source.file.name}. Parsing the document and extracting sections, criteria and requirements…
        </Loading>
      )}
      {(phase.kind === "review" || phase.kind === "generating") && (
        <CriteriaReview
          plan={phase.plan}
          onChange={(plan) => phase.kind === "review" && setPhase({ ...phase, plan })}
          onGenerate={() => generate(phase.plan, phase.replacesDraft)}
          onRestart={() => setPhase({ kind: "idle", error: null })}
          generating={phase.kind === "generating"}
          replacesDraft={phase.replacesDraft}
          error={phase.kind === "review" ? phase.error : null}
        />
      )}
      {phase.kind === "draft" && (
        <DraftView
          draft={phase.draft}
          onChange={(draft) => setPhase({ kind: "draft", draft })}
          onEditCriteria={() => setPhase({ kind: "review", plan: phase.draft.plan, error: null, replacesDraft: true })}
        />
      )}
    </div>
  );
}
