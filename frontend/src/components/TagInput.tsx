import { X } from "lucide-react";
import { useState, type KeyboardEvent } from "react";

type Props = {
  value: string[];
  onChange: (next: string[]) => void;
  placeholder: string;
  label: string;
  testId: string;
};

/** Enter or comma adds a tag; Backspace on an empty field removes the last one. */
export function TagInput({ value, onChange, placeholder, label, testId }: Props) {
  const [text, setText] = useState("");

  const commit = () => {
    const tag = text.trim();
    setText("");
    if (tag && !value.some((v) => v.toLowerCase() === tag.toLowerCase())) onChange([...value, tag]);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      commit();
    } else if (e.key === "Backspace" && text === "" && value.length > 0) {
      onChange(value.slice(0, -1));
    }
  };

  return (
    <div data-testid={testId} className="flex min-h-9 flex-wrap items-center gap-1.5 rounded-md border border-slate-300 bg-white px-2 py-1.5 focus-within:border-navy-600 focus-within:ring-2 focus-within:ring-navy-100">
      {value.map((tag) => (
        <span key={tag} className="inline-flex items-center gap-1 rounded bg-slate-100 py-0.5 pl-2 pr-1 text-xs text-slate-800 ring-1 ring-inset ring-slate-200">
          {tag}
          <button
            type="button"
            aria-label={`Remove ${tag}`}
            onClick={() => onChange(value.filter((v) => v !== tag))}
            className="rounded p-0.5 text-slate-500 hover:bg-slate-200 hover:text-slate-900"
          >
            <X className="size-3" aria-hidden />
          </button>
        </span>
      ))}
      <input
        aria-label={label}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={onKeyDown}
        onBlur={commit}
        placeholder={value.length === 0 ? placeholder : "Add more"}
        className="min-w-32 flex-1 bg-transparent text-sm outline-none placeholder:text-slate-400"
      />
    </div>
  );
}
