import { inputClass } from "../components/ui";

/** Non-negative whole number. An empty field reads as 0, matching the API's conint(ge=0). */
export function NumberInput({ value, onChange, testId }: { value: number; onChange: (n: number) => void; testId?: string }) {
  return (
    <input
      type="number"
      min={0}
      step={1}
      data-testid={testId}
      value={value}
      onChange={(e) => onChange(Math.max(0, Math.trunc(Number(e.target.value) || 0)))}
      className={`${inputClass} tabular-nums`}
    />
  );
}
