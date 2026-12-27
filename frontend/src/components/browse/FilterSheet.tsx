import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { Button, Input, Select } from "../../ui";
import { EMPTY_FILTERS, type Filters } from "./filters";

interface Props {
  open: boolean;
  filters: Filters;
  onClose: () => void;
  onApply: (patch: Partial<Filters>) => void;
}

const FIELDS = ["max_price", "min_rating", "max_eta_minutes", "min_spice", "max_spice", "include_closed"] as const;
const pickFields = (f: Filters) => Object.fromEntries(FIELDS.map((k) => [k, f[k]])) as Partial<Filters>;
const SPICE_OPTIONS = [1, 2, 3, 4, 5];

/** Bottom sheet on phones, centred panel on larger screens. Edits a draft; nothing changes until "Show results". */
export default function FilterSheet({ open, filters, onClose, onApply }: Props) {
  const [draft, setDraft] = useState<Partial<Filters>>(pickFields(filters));
  useEffect(() => {
    if (open) setDraft(pickFields(filters));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);
  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [open, onClose]);
  if (!open) return null;
  const set = (patch: Partial<Filters>) => setDraft((d) => ({ ...d, ...patch }));
  const number = (key: "max_price" | "max_eta_minutes", label: string, hint: string) => (
    <Input label={label} type="number" inputMode="numeric" min={0} placeholder={hint} value={draft[key] ?? ""} onChange={(e) => set({ [key]: e.target.value })} />
  );
  const spice = (key: "min_spice" | "max_spice", label: string) => (
    <Select label={label} value={draft[key] ?? ""} onChange={(e) => set({ [key]: e.target.value })}>
      <option value="">Any</option>
      {SPICE_OPTIONS.map((n) => <option key={n} value={String(n)}>{n}</option>)}
    </Select>
  );
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center">
      <div className="absolute inset-0 bg-stone-900/50" onClick={onClose} aria-hidden />
      <div role="dialog" aria-modal="true" aria-label="Advanced filters" className="relative max-h-[90vh] w-full max-w-md animate-rise overflow-y-auto rounded-t-3xl bg-white p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))] shadow-soft sm:rounded-card">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Advanced filters</h2>
          <button type="button" onClick={onClose} aria-label="Close filters" className="grid size-9 place-items-center rounded-lg text-stone-500 hover:bg-stone-100"><X className="size-5" /></button>
        </div>
        <div className="grid grid-cols-2 gap-4">
          {number("max_price", "Max price (₹)", "e.g. 300")}
          <Select label="Minimum rating" value={draft.min_rating ?? ""} onChange={(e) => set({ min_rating: e.target.value })}>
            <option value="">Any</option>
            {["3", "3.5", "4", "4.5"].map((r) => <option key={r} value={r}>{r}+</option>)}
          </Select>
          {number("max_eta_minutes", "Delivery within (min)", "e.g. 30")}
          <span />
          {spice("min_spice", "Spice from")}
          {spice("max_spice", "Spice up to")}
        </div>
        <label className="mt-4 flex items-center gap-3 text-sm text-stone-700">
          <input type="checkbox" className="size-5 accent-brand-600" checked={draft.include_closed === true} onChange={(e) => set({ include_closed: e.target.checked })} />
          Include closed restaurants
        </label>
        <div className="mt-6 flex gap-3">
          <Button variant="secondary" className="flex-1" onClick={() => setDraft(pickFields(EMPTY_FILTERS))}>Reset</Button>
          <Button className="flex-1" onClick={() => onApply(draft)}>Show results</Button>
        </div>
      </div>
    </div>
  );
}
