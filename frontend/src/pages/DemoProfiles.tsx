import { DIET_LABELS, allergenLabel } from "../api/extra";
import { dietMark, VegMark } from "../ui";
import type { QuickProfile } from "../auth/AuthContext";

const SAMPLE_ACCOUNTS: (QuickProfile & { blurb: string })[] = [
  { diet: "veg", allergens: ["peanut"], city: "Bengaluru", budget: 400, blurb: "A vegetarian eater avoiding peanuts" },
  { diet: "jain", allergens: ["gluten"], city: "Mumbai", budget: 500, blurb: "Jain food, no gluten" },
  { diet: "nonveg", allergens: ["shellfish"], city: "Chennai", budget: 600, blurb: "Non-veg meals, shellfish-free" },
  { diet: "eggetarian", allergens: ["dairy"], city: "Pune", budget: 400, blurb: "Eggs are fine, dairy is not" },
  { diet: "veg", allergens: ["soy"], city: "Hyderabad", budget: 350, blurb: "Vegetarian on a tighter budget" },
  { diet: "nonveg", allergens: [], city: "Delhi", budget: 700, blurb: "Anything goes, no restrictions" },
];

/** One-click sign-in with a ready-made sample account. */
export function DemoProfiles({ busy, onPick }: { busy: boolean; onPick: (p: QuickProfile) => void }) {
  return (
    <section aria-labelledby="demo-heading" className="space-y-3 border-t border-stone-200 pt-6">
      <div>
        <h2 id="demo-heading" className="text-base font-semibold">Explore with a sample account</h2>
        <p className="text-sm text-stone-500">No sign-up needed. Pick a ready-made account and start ordering right away.</p>
      </div>
      <div className="grid gap-2 sm:grid-cols-2">
        {SAMPLE_ACCOUNTS.map((p) => {
          const allergens = p.allergens.length ? `No ${p.allergens.map(allergenLabel).join(", ")}` : "No allergies";
          return (
            <button
              key={`${p.diet}-${p.city}`}
              type="button"
              disabled={busy}
              onClick={() => onPick({ diet: p.diet, allergens: p.allergens, city: p.city, budget: p.budget })}
              aria-label={`${DIET_LABELS[p.diet]}, ${allergens}, ${p.city}`}
              className="min-h-11 rounded-control border border-stone-200 bg-white p-3 text-left transition hover:border-brand-500 hover:shadow-soft disabled:opacity-50"
            >
              <span className="flex items-center gap-2 text-sm font-semibold"><VegMark type={dietMark(p.diet)} />{DIET_LABELS[p.diet]}</span>
              <span className="mt-1 block text-xs text-stone-600">{p.blurb}</span>
              <span className="block text-xs text-stone-500">{allergens} · {p.city}</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
