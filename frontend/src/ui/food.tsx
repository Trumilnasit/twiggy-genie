import { cn } from "./cn";

const MARKS = {
  veg: { color: "border-green-600", dot: "bg-green-600", label: "Vegetarian" },
  egg: { color: "border-amber-500", dot: "bg-amber-500", label: "Contains egg" },
  nonveg: { color: "border-red-600", dot: "bg-red-600", label: "Non-vegetarian" },
};
export type FoodType = keyof typeof MARKS;

/** Indian food-type mark: green dot veg, amber egg, red non-veg. */
export function VegMark({ type, className }: { type: FoodType; className?: string }) {
  const m = MARKS[type];
  return (
    <span role="img" aria-label={m.label} title={m.label} className={cn("inline-grid size-4 shrink-0 place-items-center rounded-[3px] border-2 bg-white", m.color, className)}>
      <span className={cn("size-2 rounded-full", m.dot)} />
    </span>
  );
}

/** Maps a profile diet to the mark used in summaries. */
export const dietMark = (diet: string): FoodType => (diet === "nonveg" ? "nonveg" : diet === "eggetarian" ? "egg" : "veg");

function Chilli({ on }: { on: boolean }) {
  return (
    <svg viewBox="0 0 24 24" className={cn("size-4", on ? "text-red-500" : "text-stone-300")} fill="currentColor" aria-hidden>
      <path d="M15 3c.8-.4 1.8 0 2 .9.1.5-.1 1-.6 1.3C16.4 12 11 19 4.5 19.5c-1.2.1-1.6-1.3-.6-1.9C7.5 15.5 9 11 8.5 7.5c-.1-.8.8-1.3 1.5-.8 1.2.9 2.8.5 3.5-.6.4-.6.8-1.8 1.5-3.1z" />
    </svg>
  );
}

/** Spice level 1-5 as chillies: <SpiceMeter level={3} />. */
export function SpiceMeter({ level, className }: { level: number; className?: string }) {
  return (
    <span role="img" aria-label={`Spice level ${level} of 5`} className={cn("inline-flex", className)}>
      {[1, 2, 3, 4, 5].map((n) => <Chilli key={n} on={n <= level} />)}
    </span>
  );
}
