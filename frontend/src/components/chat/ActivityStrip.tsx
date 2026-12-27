import { useState } from "react";
import { Check, ChevronDown, TriangleAlert } from "lucide-react";
import type { TraceInfo } from "../../api/chatTypes";
import { cn } from "../../ui";
const LABELS: Record<string, [done: string, failed: string]> = {
  search_restaurants: ["Looked at restaurants", "Couldn't search restaurants"],
  get_menu: ["Looked at the menu", "Couldn't open the menu"],
  add_to_cart: ["Added to your cart", "Couldn't add to your cart"],
  view_cart: ["Checked your cart", "Couldn't check your cart"],
  preview_order: ["Prepared your order summary", "Couldn't prepare the summary"],
  track_order: ["Checked your order", "Couldn't check your order"],
  ask_clarification: ["Asked a question", "Couldn't ask a question"],
};
const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
const countIn = (text: string, word: string) => Number(new RegExp(`(\\d+)\\s+${word}`).exec(text)?.[1] ?? 0);
/** Plain-language label for one step; unknown steps never leak their internal name. */
export function labelFor(t: TraceInfo): string {
  const known = LABELS[t.tool];
  if (!known) return t.ok ? "Worked on your request" : "Couldn't finish a step";
  return t.ok ? known[0] : known[1];
}
/** Short customer summary of a whole turn, e.g. "Looked at 3 restaurants · Added 1 item". */
export function summarize(traces: TraceInfo[]): string {
  const parts = new Set<string>();
  for (const t of traces) {
    const restaurants = t.tool === "search_restaurants" && t.ok ? countIn(t.result_summary, "restaurant") : 0;
    const added = t.tool === "add_to_cart" && t.ok ? countIn(t.result_summary, "item") || 1 : 0;
    parts.add(restaurants ? `Looked at ${plural(restaurants, "restaurant")}` : added ? `Added ${plural(added, "item")}` : labelFor(t));
  }
  return [...parts].join(" · ");
}
/** One quiet, collapsed line per turn; opening it lists the steps in plain words. */
export default function ActivityStrip({ traces }: { traces: TraceInfo[] }) {
  const [open, setOpen] = useState(false);
  if (traces.length === 0) return null;
  return (
    <div className="text-xs text-stone-500">
      <button
        type="button"
        aria-expanded={open}
        aria-label="What Genie did"
        onClick={() => setOpen(!open)}
        className="flex min-h-8 max-w-full items-center gap-1 rounded-lg px-1 text-left hover:text-stone-700"
      >
        <span className="min-w-0 truncate">{summarize(traces)}</span>
        <ChevronDown aria-hidden className={cn("size-3.5 shrink-0 transition", open && "rotate-180")} />
      </button>
      {open && (
        <ul className="mt-1 space-y-1 rounded-xl bg-stone-50 px-3 py-2">
          {traces.map((t, i) => (
            <li key={i} className="flex items-center gap-2">
              {t.ok ? <Check aria-hidden className="size-3.5 shrink-0 text-green-600" /> : <TriangleAlert aria-hidden className="size-3.5 shrink-0 text-amber-600" />}
              <span>{labelFor(t)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
