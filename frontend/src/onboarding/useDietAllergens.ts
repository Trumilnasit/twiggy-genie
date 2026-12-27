import { useEffect, useState } from "react";
import { api } from "../api/client";
import { ALLERGENS, DIET_LABELS } from "../api/extra";

/**
 * Allergens worth offering for a diet, from the dishes the server actually has. Anything the user already
 * selected stays visible (safety first); unselected ones that never occur for this diet are hidden.
 * Until the server answers (or if it fails) all allergens are shown.
 */
export function useDietAllergens(diet: string | null, selected: string[]) {
  const [found, setFound] = useState<string[] | null>(null);
  useEffect(() => {
    let current = true;
    setFound(null);
    if (!diet) return;
    api.get<{ allergens?: string[] }>(`/api/allergens?diet=${encodeURIComponent(diet)}`)
      .then((r) => current && setFound(Array.isArray(r.allergens) ? r.allergens : null))
      .catch(() => current && setFound(null));
    return () => { current = false; };
  }, [diet]);
  const shown = found ? ALLERGENS.filter((a) => found.includes(a) || selected.includes(a)) : ALLERGENS;
  const note = found && diet ? `Showing allergens found in ${(DIET_LABELS[diet] ?? diet).toLowerCase()} dishes.` : "";
  return { shown, note };
}
