import { useEffect, useState } from "react";
import { Building2, Drumstick, Egg, Flower2, Leaf, Milk, Nut, Pencil, Shell, Wheat, Bean, TreeDeciduous, type LucideIcon, Ban } from "lucide-react";
import { api, type Diet } from "../api/client";
import { DIET_LABELS, allergenLabel, type Neighbourhood } from "../api/extra";
import { Card, Chip, Input, SelectCard, Textarea, VegMark, type FoodType } from "../ui";
import { useDietAllergens } from "./useDietAllergens";
import { BUDGET_PRESETS, CITIES, type OnboardingDraft } from "./model";

interface StepProps {
  draft: OnboardingDraft;
  update: (patch: Partial<OnboardingDraft>) => void;
}

export function StepHeader({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div className="mb-6">
      <h1 className="text-2xl font-bold sm:text-3xl">{title}</h1>
      <p className="mt-1 text-stone-500">{subtitle}</p>
    </div>
  );
}

export function NameStep({ draft, update }: StepProps) {
  return (
    <Input label="Full name" autoComplete="name" value={draft.name} onChange={(e) => update({ name: e.target.value })} hint="This is how Genie will greet you." />
  );
}

const DIETS: { value: Diet; icon: LucideIcon; mark: FoodType; description: string }[] = [
  { value: "veg", icon: Leaf, mark: "veg", description: "Plant-based dishes and dairy. No egg, meat or fish." },
  { value: "eggetarian", icon: Egg, mark: "egg", description: "Vegetarian dishes plus eggs." },
  { value: "jain", icon: Flower2, mark: "veg", description: "Jain-friendly dishes only, no root vegetables." },
  { value: "nonveg", icon: Drumstick, mark: "nonveg", description: "Everything on the menu, including meat and seafood." },
];

export function DietStep({ draft, update }: StepProps) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {DIETS.map((d) => (
        <SelectCard key={d.value} selected={draft.diet === d.value} onClick={() => update({ diet: d.value })} icon={d.icon} title={DIET_LABELS[d.value]} description={d.description} adornment={<VegMark type={d.mark} />} />
      ))}
    </div>
  );
}

const ALLERGEN_ICONS: Record<string, LucideIcon> = { dairy: Milk, gluten: Wheat, soy: Bean, peanut: Nut, tree_nut: TreeDeciduous, egg: Egg, shellfish: Shell };

export function AllergyStep({ draft, update }: StepProps) {
  const toggle = (a: string) =>
    update({ noAllergies: false, allergens: draft.allergens.includes(a) ? draft.allergens.filter((x) => x !== a) : [...draft.allergens, a] });
  const { shown, note } = useDietAllergens(draft.diet, draft.allergens);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {shown.map((a) => (
          <Chip key={a} selected={draft.allergens.includes(a)} icon={ALLERGEN_ICONS[a]} onClick={() => toggle(a)} className="capitalize">{allergenLabel(a)}</Chip>
        ))}
        <Chip selected={draft.noAllergies} icon={Ban} onClick={() => update({ noAllergies: !draft.noAllergies, allergens: [] })}>No allergies</Chip>
      </div>
      {note && <p className="text-sm text-stone-500">{note}</p>}
      <p className="text-sm text-stone-500">Genie never adds a dish that lists any of these. You can change this later, but only from your profile.</p>
    </div>
  );
}

export function AddressStep({ draft, update }: StepProps) {
  const [options, setOptions] = useState<Neighbourhood[]>([]);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    if (!draft.city) return;
    setLoading(true);
    api.get<{ neighbourhoods: Neighbourhood[] }>(`/api/neighbourhoods?city=${encodeURIComponent(draft.city)}`)
      .then((r) => setOptions(r.neighbourhoods))
      .catch(() => setOptions([]))
      .finally(() => setLoading(false));
  }, [draft.city]);

  return (
    <div className="space-y-6">
      <fieldset>
        <legend className="mb-2 text-sm font-medium text-stone-700">City</legend>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {CITIES.map((c) => (
            <SelectCard key={c} selected={draft.city === c} icon={Building2} title={c} onClick={() => update({ city: c, neighbourhood: null })} />
          ))}
        </div>
      </fieldset>
      {draft.city && (
        <fieldset>
          <legend className="mb-2 text-sm font-medium text-stone-700">Neighbourhood</legend>
          {loading ? <p className="text-sm text-stone-500">Loading neighbourhoods…</p> : (
            <div className="flex flex-wrap gap-2">
              {options.map((n) => <Chip key={n.name} selected={draft.neighbourhood === n.name} onClick={() => update({ neighbourhood: n.name })}>{n.name}</Chip>)}
            </div>
          )}
        </fieldset>
      )}
      <Textarea label="Address" placeholder="Flat / house no., street, landmark" value={draft.addressLine} onChange={(e) => update({ addressLine: e.target.value })} />
    </div>
  );
}

export function BudgetStep({ draft, update, goTo }: StepProps & { goTo: (step: number) => void }) {
  const rows: [string, string, number][] = [
    ["Name", draft.name.trim(), 0],
    ["Diet", draft.diet ? DIET_LABELS[draft.diet] : "", 1],
    ["Allergies", draft.allergens.length ? draft.allergens.map(allergenLabel).join(", ") : "None", 2],
    ["Delivery", `${draft.addressLine.trim()}, ${draft.neighbourhood}, ${draft.city}`, 3],
  ];
  return (
    <div className="space-y-6">
      <div className="space-y-3">
        <div className="flex flex-wrap gap-2" role="group" aria-label="Budget presets">
          {BUDGET_PRESETS.map((b) => (
            <Chip key={b} selected={draft.budget === String(b)} onClick={() => update({ budget: String(b) })}>₹{b}</Chip>
          ))}
        </div>
        <Input label="Or enter your own (₹)" inputMode="numeric" value={draft.budget} onChange={(e) => update({ budget: e.target.value.replace(/\D/g, "") })} hint="Genie warns you before an order goes above this." />
      </div>
      <Card className="divide-y divide-stone-100" aria-label="Review your choices">
        {rows.map(([label, value, step]) => (
          <div key={label} className="flex items-start justify-between gap-4 p-4 text-sm">
            <div className="min-w-0"><p className="text-stone-500">{label}</p><p className="break-words font-medium text-stone-900">{value}</p></div>
            <button type="button" onClick={() => goTo(step)} aria-label={`Edit ${label.toLowerCase()}`} className="flex shrink-0 items-center gap-1 text-brand-700 hover:underline"><Pencil className="size-3.5" />Edit</button>
          </div>
        ))}
      </Card>
    </div>
  );
}
