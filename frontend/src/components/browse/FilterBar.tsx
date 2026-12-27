import { useState } from "react";
import { Search, SlidersHorizontal, Utensils, X } from "lucide-react";
import { CUISINES } from "../../api/extra";
import { Chip, cn } from "../../ui";
import { themeFor } from "./cuisine";
import { activeFilters, EMPTY_FILTERS, isQuickOn, QUICK_FILTERS, type Filters } from "./filters";
import FilterSheet from "./FilterSheet";

interface Props {
  filters: Filters;
  onChange: (patch: Partial<Filters>) => void;
  onClear: () => void;
}

function CuisinePills({ value, onPick }: { value: string; onPick: (cuisine: string) => void }) {
  const pill = (label: string, Icon: typeof Utensils, selected: boolean, cuisine: string) => (
    <button
      key={label}
      type="button"
      aria-pressed={selected}
      onClick={() => onPick(cuisine)}
      className={cn(
        "flex shrink-0 items-center gap-2 rounded-full border px-3.5 py-2 text-sm font-medium transition",
        selected ? "border-brand-500 bg-brand-600 text-white" : "border-stone-200 bg-white text-stone-700 hover:border-stone-300",
      )}
    >
      <Icon className="size-4" aria-hidden />{label}
    </button>
  );
  return (
    <div role="group" aria-label="Cuisine" className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:px-0">
      {pill("All", Utensils, value === "", "")}
      {CUISINES.map((c) => pill(c, themeFor(c).icon, value === c, c))}
    </div>
  );
}

export default function FilterBar({ filters, onChange, onClear }: Props) {
  const [sheetOpen, setSheetOpen] = useState(false);
  const active = activeFilters(filters);
  return (
    <div className="sticky top-16 z-10 -mx-4 space-y-3 border-b border-stone-200 bg-stone-50/95 px-4 py-3 backdrop-blur sm:mx-0 sm:rounded-b-card">
      <div className="relative">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-stone-400" aria-hidden />
        <input
          type="search"
          aria-label="Search dishes or restaurants"
          placeholder="Search dishes or restaurants"
          value={filters.query}
          onChange={(e) => onChange({ query: e.target.value })}
          className="h-11 w-full rounded-control border border-stone-300 bg-white pl-10 pr-3 text-sm placeholder:text-stone-400 focus:border-brand-500 focus:outline-none focus:ring-4 focus:ring-brand-100"
        />
      </div>
      <CuisinePills value={filters.cuisine} onPick={(cuisine) => onChange({ cuisine })} />
      <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:px-0">
        {QUICK_FILTERS.map(({ label, patch }) => {
          const on = isQuickOn(filters, patch);
          const off = Object.fromEntries(Object.keys(patch).map((k) => [k, EMPTY_FILTERS[k as keyof Filters]]));
          return (
            <Chip key={label} selected={on} className="shrink-0 py-1.5" onClick={() => onChange(on ? off : patch)}>{label}</Chip>
          );
        })}
        <button
          type="button"
          onClick={() => setSheetOpen(true)}
          className="flex shrink-0 items-center gap-2 rounded-full border border-stone-300 bg-white px-4 py-1.5 text-sm font-medium text-stone-700 hover:border-stone-400"
        >
          <SlidersHorizontal className="size-4" aria-hidden />Advanced filters
        </button>
      </div>
      {active.length > 0 && (
        <ul aria-label="Active filters" className="flex flex-wrap items-center gap-2">
          {active.map(({ key, label }) => (
            <li key={key}>
              <button
                type="button"
                aria-label={`Remove filter ${label}`}
                onClick={() => onChange({ [key]: EMPTY_FILTERS[key] })}
                className="flex items-center gap-1 rounded-full bg-stone-800 py-1 pl-3 pr-2 text-xs font-medium text-white hover:bg-stone-700"
              >
                {label}<X className="size-3.5" aria-hidden />
              </button>
            </li>
          ))}
          <li><button type="button" onClick={onClear} className="px-1 text-xs font-medium text-brand-700 hover:underline">Clear all</button></li>
        </ul>
      )}
      <FilterSheet open={sheetOpen} filters={filters} onClose={() => setSheetOpen(false)} onApply={(patch) => { onChange(patch); setSheetOpen(false); }} />
    </div>
  );
}
