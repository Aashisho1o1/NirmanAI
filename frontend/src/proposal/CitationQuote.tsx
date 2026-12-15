import { Check, ChevronRight, TriangleAlert } from "lucide-react";
import type { Citation } from "../types";

/** Collapsed: page and verification state. Expanded: the exact quote the RFP analyzer cited. */
export function CitationQuote({ citation }: { citation: Citation }) {
  const where = [citation.page !== null && `p. ${citation.page}`, citation.section_ref].filter(Boolean).join(" · ");
  return (
    <details data-testid="citation" data-verified={citation.verified} className="group text-xs">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 text-slate-600 hover:text-slate-900 [&::-webkit-details-marker]:hidden">
        <ChevronRight className="size-3.5 transition-transform group-open:rotate-90" aria-hidden />
        <span>RFP quote{where && `, ${where}`}</span>
        {citation.verified ? (
          <span data-testid="quote-verified" className="inline-flex items-center gap-0.5 font-medium text-emerald-700">
            <Check className="size-3.5" aria-hidden />
            Verified
          </span>
        ) : (
          <span data-testid="quote-unverified" className="inline-flex items-center gap-1 rounded bg-amber-50 px-1.5 py-0.5 font-medium text-amber-800 ring-1 ring-inset ring-amber-300">
            <TriangleAlert className="size-3" aria-hidden />
            Quote not found in document
          </span>
        )}
      </summary>
      <blockquote className="mt-1.5 border-l-2 border-slate-300 bg-slate-50 py-1.5 pl-3 pr-2 font-serif text-[13px] leading-relaxed text-slate-800">
        "{citation.quote}"
      </blockquote>
    </details>
  );
}
