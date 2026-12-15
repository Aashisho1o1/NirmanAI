import { Check, Copy, Download } from "lucide-react";
import { useState } from "react";
import { exportUrl, fetchMarkdownExport } from "../api";
import { Button, errorMessage } from "../components/ui";

type CopyState = { kind: "idle" } | { kind: "copying" } | { kind: "copied" } | { kind: "error"; message: string };

const linkClass =
  "inline-flex h-9 items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3.5 text-sm font-medium text-slate-800 hover:bg-slate-50";

async function copyToClipboard(text: Promise<string>) {
  if (!navigator.clipboard) throw new Error("This page cannot use the clipboard. Use Download .md instead.");
  // A ClipboardItem built from a promise keeps the click's user activation across the fetch, which Safari requires.
  const blob = text.then((t) => new Blob([t], { type: "text/plain" }));
  await Promise.all([text, navigator.clipboard.write([new ClipboardItem({ "text/plain": blob })])]);
}

export function ExportBar({ draftId }: { draftId: string }) {
  const [copy, setCopy] = useState<CopyState>({ kind: "idle" });

  const copyMarkdown = async () => {
    setCopy({ kind: "copying" });
    try {
      await copyToClipboard(fetchMarkdownExport(draftId));
      setCopy({ kind: "copied" });
      setTimeout(() => setCopy((c) => (c.kind === "copied" ? { kind: "idle" } : c)), 2000);
    } catch (err) {
      setCopy({ kind: "error", message: errorMessage(err) });
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2" data-testid="export-bar">
      <Button
        data-testid="copy-markdown"
        busy={copy.kind === "copying"}
        onClick={copyMarkdown}
        icon={copy.kind === "copied" ? <Check className="size-4 text-emerald-700" aria-hidden /> : <Copy className="size-4" aria-hidden />}
      >
        {copy.kind === "copied" ? "Copied" : "Copy Markdown"}
      </Button>
      <a href={exportUrl(draftId, "md")} download data-testid="export-md" className={linkClass}>
        <Download className="size-4" aria-hidden />
        Download .md
      </a>
      <a href={exportUrl(draftId, "docx")} download data-testid="export-docx" className={linkClass}>
        <Download className="size-4" aria-hidden />
        Download .docx
      </a>
      {copy.kind === "error" && <span role="alert" className="text-sm text-rose-700">Copy failed. {copy.message}</span>}
    </div>
  );
}
