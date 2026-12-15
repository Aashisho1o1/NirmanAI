import { Pencil, Save } from "lucide-react";
import { useState } from "react";
import { editSection } from "../api";
import { Badge, Button, Notice, errorMessage, inputClass } from "../components/ui";
import type { DraftSection, ProposalDraft } from "../types";
import { Markdown } from "./Markdown";

type Edit = { kind: "viewing" } | { kind: "editing"; text: string; saving: boolean; error: string | null };

type Props = { draftId: string; section: DraftSection; onSaved: (draft: ProposalDraft) => void };

export function DraftSectionCard({ draftId, section, onSaved }: Props) {
  const [edit, setEdit] = useState<Edit>({ kind: "viewing" });

  const save = async (text: string) => {
    setEdit({ kind: "editing", text, saving: true, error: null });
    try {
      onSaved(await editSection({ draftId, sectionKey: section.key, markdown: text }));
      setEdit({ kind: "viewing" });
    } catch (err) {
      setEdit({ kind: "editing", text, saving: false, error: errorMessage(err) });
    }
  };

  return (
    <article id={`draft-${section.key}`} data-testid="draft-section" data-section-key={section.key} className="scroll-mt-32 rounded-lg border border-slate-200 bg-white shadow-xs">
      <header className="flex items-center justify-between gap-3 border-b border-slate-200 px-5 py-3">
        <div className="flex items-center gap-2">
          <h3 className="text-base font-semibold text-slate-900">{section.title}</h3>
          {section.needs_input.length > 0 ? (
            <Badge tone="amber">{section.needs_input.length} need human input</Badge>
          ) : (
            <Badge tone="emerald">Complete</Badge>
          )}
        </div>
        {edit.kind === "viewing" && (
          <Button size="sm" data-testid="edit-section" onClick={() => setEdit({ kind: "editing", text: section.markdown, saving: false, error: null })} icon={<Pencil className="size-3.5" aria-hidden />}>
            Edit
          </Button>
        )}
      </header>
      <div className="px-5 py-4">
        {edit.kind === "viewing" ? (
          <Markdown source={section.markdown} />
        ) : (
          <div className="space-y-3">
            <textarea
              data-testid="section-editor"
              aria-label={`Edit ${section.title}`}
              rows={Math.min(24, Math.max(8, edit.text.split("\n").length + 2))}
              value={edit.text}
              disabled={edit.saving}
              onChange={(e) => setEdit({ ...edit, text: e.target.value })}
              className={`${inputClass} font-mono text-[13px] leading-relaxed`}
            />
            {edit.error && <Notice tone="error">Section not saved. {edit.error}</Notice>}
            <div className="flex items-center gap-2">
              <Button variant="primary" size="sm" data-testid="save-section" busy={edit.saving} disabled={edit.text === section.markdown} onClick={() => save(edit.text)} icon={<Save className="size-3.5" aria-hidden />}>
                Save section
              </Button>
              <Button size="sm" variant="ghost" disabled={edit.saving} onClick={() => setEdit({ kind: "viewing" })}>
                Cancel
              </Button>
              <span className="text-xs text-slate-500">Markdown. Keep [NEEDS HUMAN INPUT: ...] markers until you have the fact.</span>
            </div>
          </div>
        )}
      </div>
    </article>
  );
}
