import { useState } from "react";
import { CircleHelp, ShieldCheck } from "lucide-react";
import { DIET_LABELS, allergenLabel, type ProfileApplied } from "../../api/extra";

/** Tells the user their diet and allergens are already applied, and how many dishes that hid. */
export default function SafetyBanner({ profile, hidden }: { profile: ProfileApplied; hidden: number }) {
  const [why, setWhy] = useState(false);
  const diet = (DIET_LABELS[profile.diet] ?? profile.diet).toLowerCase();
  const allergens = profile.allergens.map(allergenLabel).join(", ");
  return (
    <div className="space-y-1.5">
      <p className="flex items-start gap-2 rounded-control bg-green-50 px-3.5 py-2.5 text-sm text-green-900">
        <ShieldCheck className="mt-0.5 size-4 shrink-0" aria-hidden />
        <span>Showing dishes that fit your {diet} diet{allergens ? ` and avoid ${allergens}` : ""}.</span>
      </p>
      {hidden > 0 && (
        <div className="px-1 text-xs text-stone-500">
          <span>{hidden} dishes hidden for your allergies and diet</span>
          <button
            type="button"
            aria-expanded={why}
            aria-controls="hidden-why"
            onClick={() => setWhy((w) => !w)}
            className="ml-2 inline-flex items-center gap-1 font-medium text-brand-700 hover:underline"
          >
            <CircleHelp className="size-3.5" aria-hidden />why?
          </button>
          {why && (
            <p id="hidden-why" role="note" className="mt-1.5 rounded-lg bg-stone-100 p-2.5 text-stone-600">
              Dishes that list one of your allergens, or don't match your diet, are removed from search so you never add them by mistake. Open a restaurant to see every dish and the reason it's not suitable.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
