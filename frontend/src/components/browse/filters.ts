export interface Filters {
  query: string;
  cuisine: string;
  veg_only: boolean;
  max_price: string;
  min_rating: string;
  max_eta_minutes: string;
  min_spice: string;
  max_spice: string;
  include_closed: boolean;
}

export const EMPTY_FILTERS: Filters = {
  query: "", cuisine: "", veg_only: false, max_price: "", min_rating: "", max_eta_minutes: "",
  min_spice: "", max_spice: "", include_closed: false,
};

const BOOLEANS: (keyof Filters)[] = ["veg_only", "include_closed"];

export function fromParams(params: URLSearchParams): Filters {
  const f = { ...EMPTY_FILTERS } as Record<string, string | boolean>;
  for (const key of Object.keys(EMPTY_FILTERS) as (keyof Filters)[]) {
    const value = params.get(key);
    if (value !== null) f[key] = BOOLEANS.includes(key) ? value === "true" : value;
  }
  return f as unknown as Filters;
}

export function toQuery(f: Filters): string {
  const p = new URLSearchParams();
  for (const [key, value] of Object.entries(f)) if (value !== "" && value !== false) p.set(key, String(value));
  return p.toString();
}

/** One-tap filters. Each sets one field; it is "on" while that field holds the same value. */
export const QUICK_FILTERS: { label: string; patch: Partial<Filters> }[] = [
  { label: "Veg only", patch: { veg_only: true } },
  { label: "Under ₹300", patch: { max_price: "300" } },
  { label: "Rating 4.0+", patch: { min_rating: "4" } },
  { label: "Fast delivery ≤30 min", patch: { max_eta_minutes: "30" } },
  { label: "Spicy", patch: { min_spice: "4" } },
];

export const isQuickOn = (f: Filters, patch: Partial<Filters>) =>
  Object.entries(patch).every(([k, v]) => f[k as keyof Filters] === v);

/** What each active filter looks like as a removable chip. */
export function activeFilters(f: Filters): { key: keyof Filters; label: string }[] {
  const chips: { key: keyof Filters; label: string }[] = [];
  if (f.query) chips.push({ key: "query", label: `“${f.query}”` });
  if (f.cuisine) chips.push({ key: "cuisine", label: f.cuisine });
  if (f.veg_only) chips.push({ key: "veg_only", label: "Veg only" });
  if (f.max_price) chips.push({ key: "max_price", label: `Under ₹${f.max_price}` });
  if (f.min_rating) chips.push({ key: "min_rating", label: `Rating ${f.min_rating}+` });
  if (f.max_eta_minutes) chips.push({ key: "max_eta_minutes", label: `≤ ${f.max_eta_minutes} min` });
  if (f.min_spice) chips.push({ key: "min_spice", label: `Spice ${f.min_spice}+` });
  if (f.max_spice) chips.push({ key: "max_spice", label: `Spice up to ${f.max_spice}` });
  if (f.include_closed) chips.push({ key: "include_closed", label: "Including closed" });
  return chips;
}
