import { cn } from "../../ui";

/** Total against the profile budget: green while comfortable, amber when close, red when over. */
export function BudgetMeter({ total, budget }: { total: number; budget: number | null }) {
  if (!budget) return null;
  const over = total > budget;
  const pct = Math.min(100, Math.round((total / budget) * 100));
  const tone = over ? "bg-red-500" : pct >= 85 ? "bg-amber-500" : "bg-green-500";
  return (
    <div>
      <p className={cn("mb-1.5 text-sm", over ? "font-medium text-red-700" : "text-stone-600")}>
        {over ? `₹${total - budget} over your ₹${budget} budget` : `₹${total} of your ₹${budget} budget`}
      </p>
      <div role="progressbar" aria-label="Budget used" aria-valuemin={0} aria-valuemax={budget} aria-valuenow={Math.min(total, budget)} data-state={over ? "over" : "ok"} className="h-2 overflow-hidden rounded-full bg-stone-200">
        <div className={cn("h-full rounded-full transition-all duration-300", tone)} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
