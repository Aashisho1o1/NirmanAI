import type { ReactNode } from "react";

// The subset backend/engine/export.py renders: headings, bullets, numbered lists, bold, paragraphs.
type Block =
  | { kind: "heading"; level: number; text: string }
  | { kind: "list"; ordered: boolean; items: string[] }
  | { kind: "paragraph"; text: string };

const HEADING = /^(#{1,6})\s+(.*)$/;
const BULLET = /^\s*[-*]\s+(.*)$/;
const NUMBERED = /^\s*\d+[.)]\s+(.*)$/;
// Same pattern as INLINE in backend/engine/export.py.
const INLINE = /(\[NEEDS HUMAN INPUT:[^\]]*\]|\*\*[^*]+\*\*)/;

function parseMarkdown(source: string): Block[] {
  const blocks: Block[] = [];
  let paragraph: string[] = [];
  const flush = () => {
    if (paragraph.length) blocks.push({ kind: "paragraph", text: paragraph.join(" ") });
    paragraph = [];
  };

  for (const line of source.split("\n")) {
    const heading = HEADING.exec(line);
    const item = BULLET.exec(line) ?? NUMBERED.exec(line);
    if (heading) {
      flush();
      const [, hashes = "", text = ""] = heading;
      blocks.push({ kind: "heading", level: hashes.length, text });
    } else if (item) {
      flush();
      const [, text = ""] = item;
      const ordered = NUMBERED.test(line);
      const last = blocks.at(-1);
      if (last?.kind === "list" && last.ordered === ordered) last.items.push(text);
      else blocks.push({ kind: "list", ordered, items: [text] });
    } else if (line.trim() === "") {
      flush();
    } else {
      paragraph.push(line.trim());
    }
  }
  flush();
  return blocks;
}

function inline(text: string): ReactNode[] {
  return text.split(INLINE).filter(Boolean).map((piece, i) => {
    if (piece.startsWith("[NEEDS HUMAN INPUT:")) {
      return <mark key={i} data-testid="needs-input" className="rounded bg-amber-100 px-1 py-0.5 font-medium text-amber-900 ring-1 ring-inset ring-amber-300">{piece}</mark>;
    }
    if (piece.startsWith("**") && piece.endsWith("**")) return <strong key={i}>{piece.slice(2, -2)}</strong>;
    return piece;
  });
}

const HEADING_CLASS = ["text-base font-semibold", "text-base font-semibold", "text-sm font-semibold", "text-sm font-semibold"];

export function Markdown({ source }: { source: string }) {
  return (
    <div className="space-y-2.5 text-sm leading-relaxed text-slate-800">
      {parseMarkdown(source).map((block, i) => {
        switch (block.kind) {
          case "heading":
            return <p key={i} role="heading" aria-level={block.level + 2} className={`pt-1 text-slate-900 ${HEADING_CLASS[block.level - 1] ?? "text-sm font-semibold"}`}>{inline(block.text)}</p>;
          case "list": {
            const List = block.ordered ? "ol" : "ul";
            return (
              <List key={i} className={`space-y-1 pl-5 ${block.ordered ? "list-decimal" : "list-disc"}`}>
                {block.items.map((item, j) => <li key={j}>{inline(item)}</li>)}
              </List>
            );
          }
          case "paragraph":
            return <p key={i}>{inline(block.text)}</p>;
          default: {
            const exhaustive: never = block;
            return exhaustive;
          }
        }
      })}
    </div>
  );
}
