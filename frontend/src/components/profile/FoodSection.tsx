import { Bean, Egg, Milk, Nut, Shell, TreeDeciduous, Utensils, Wheat, type LucideIcon } from "lucide-react";
import { allergenLabel } from "../../api/extra";
import { useDietAllergens } from "../../onboarding/useDietAllergens";
import { DietStep } from "../../onboarding/steps";
import { Chip } from "../../ui";
import { FieldError, Section } from "./Section";
import type { SectionProps } from "./model";
const ICONS: Record<string, LucideIcon> = { dairy: Milk, gluten: Wheat, soy: Bean, peanut: Nut, tree_nut: TreeDeciduous, egg: Egg, shellfish: Shell };
export function FoodSection({ draft, update, errors }: SectionProps) {
  const toggle = (a: string) =>
    update({ allergens: draft.allergens.includes(a) ? draft.allergens.filter((x) => x !== a) : [...draft.allergens, a] });
  const { shown, note } = useDietAllergens(draft.diet, draft.allergens);
  return (
    <Section icon={Utensils} title="Food preferences" description="Diet and allergies are enforced by the app itself, not just by Genie.">
      <div className="space-y-6">
        <div>
          <h3 className="mb-2 text-sm font-medium text-stone-700">Diet</h3>
          <DietStep draft={draft} update={update} />
          <FieldError message={errors.diet} />
        </div>
        <div>
          <h3 className="mb-2 text-sm font-medium text-stone-700">Allergies</h3>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Allergies">
            {shown.map((a) => (
              <Chip key={a} selected={draft.allergens.includes(a)} icon={ICONS[a]} onClick={() => toggle(a)} className="capitalize">{allergenLabel(a)}</Chip>
            ))}
          </div>
          {note && <p className="mt-3 text-sm text-stone-500">{note}</p>}
          <p className="mt-3 text-sm text-stone-500">Genie and the app never add dishes with these. Nothing but this page can change them.</p>
          <FieldError message={errors.allergens} />
        </div>
      </div>
    </Section>
  );
}
