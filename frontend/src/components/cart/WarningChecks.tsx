import { AlertTriangle } from "lucide-react";
import type { Preview } from "../../api/client";

/** Plain-language text for each warning code the backend can attach to a preview. */
export function warningText(code: string, preview: Preview): string {
  if (code === "OVER_BUDGET") return `I know this is ₹${preview.over_budget_by ?? 0} over my budget`;
  if (code === "HIGH_VALUE") return "I understand this is a high-value order above ₹2,000";
  return `I understand: ${code.toLowerCase().replace(/_/g, " ")}`;
}

/** One required checkbox per warning; the parent keeps the ticked set. */
export function WarningChecks({ preview, ticked, onToggle }: { preview: Preview; ticked: string[]; onToggle: (code: string) => void }) {
  if (preview.warnings.length === 0) return null;
  return (
    <fieldset className="space-y-3 rounded-card border border-amber-300 bg-amber-50 p-4">
      <legend className="flex items-center gap-2 px-1 text-sm font-semibold text-amber-900"><AlertTriangle className="size-4" aria-hidden />Please confirm before ordering</legend>
      {preview.warnings.map((code) => (
        <label key={code} className="flex cursor-pointer items-start gap-3 text-sm text-amber-950">
          <input type="checkbox" checked={ticked.includes(code)} onChange={() => onToggle(code)} className="mt-0.5 size-4 accent-brand-600" />
          <span>{warningText(code, preview)}</span>
        </label>
      ))}
    </fieldset>
  );
}
