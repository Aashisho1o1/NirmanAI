import { FileText, Upload } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { Button, Notice } from "../components/ui";
import type { Opportunity } from "../types";

const MAX_UPLOAD_BYTES = 20 * 1024 * 1024;

export type RfpSource = { kind: "sample" } | { kind: "upload"; file: File };

type Props = { opportunity: Opportunity; onAnalyze: (source: RfpSource) => void; error: string | null };

export function RfpSourcePicker({ opportunity, onAnalyze, error }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [tooLarge, setTooLarge] = useState<string | null>(null);

  // Size is checked here to avoid a pointless 20 MB upload; the server judges whether it is a PDF.
  const take = (file: File | undefined) => {
    if (!file) return;
    if (file.size > MAX_UPLOAD_BYTES) {
      setTooLarge(`${file.name} is ${(file.size / 1024 / 1024).toFixed(1)} MB. The limit is 20 MB.`);
      return;
    }
    setTooLarge(null);
    onAnalyze({ kind: "upload", file });
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    take(e.dataTransfer.files[0]);
  };

  return (
    <div className="space-y-3">
      {error && <Notice tone="error" testId="analyze-error">RFP analysis failed. {error}</Notice>}
      {tooLarge && <Notice tone="error" testId="upload-too-large">{tooLarge}</Notice>}
      <div className="grid gap-4 md:grid-cols-2">
        <div className="flex flex-col justify-between gap-4 rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
          <div>
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <FileText className="size-4 text-slate-500" aria-hidden />
              Sample RFP (synthetic)
            </h3>
            <p className="mt-1 text-sm text-slate-600">
              {opportunity.rfp_ref
                ? "A synthetic solicitation bundled with the sample data for this opportunity. It is not an official document."
                : "No sample RFP is bundled for this opportunity. Upload the solicitation PDF instead."}
            </p>
          </div>
          <Button variant="primary" data-testid="use-sample-rfp" disabled={!opportunity.rfp_ref} onClick={() => onAnalyze({ kind: "sample" })}>
            Use bundled sample RFP
          </Button>
        </div>

        <div
          data-testid="rfp-dropzone"
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`flex flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed p-5 text-center transition-colors ${
            dragging ? "border-navy-600 bg-navy-50" : "border-slate-300 bg-white"
          }`}
        >
          <Upload className="size-5 text-slate-500" aria-hidden />
          <p className="text-sm font-medium text-slate-900">Drop the solicitation PDF here</p>
          <p className="text-xs text-slate-500">PDF only, up to 20 MB</p>
          <input
            ref={input}
            type="file"
            accept="application/pdf,.pdf"
            data-testid="rfp-file-input"
            className="sr-only"
            onChange={(e) => {
              take(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <Button size="sm" onClick={() => input.current?.click()}>Choose file</Button>
        </div>
      </div>
    </div>
  );
}
