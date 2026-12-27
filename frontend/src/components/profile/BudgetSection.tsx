import { Wallet } from "lucide-react";
import { BUDGET_PRESETS } from "../../onboarding/model";
import { Chip, Input } from "../../ui";
import { Section } from "./Section";
import type { SectionProps } from "./model";
export function BudgetSection({ draft, update, errors }: SectionProps) {
  return (
    <Section icon={Wallet} title="Budget" description="Genie warns you before an order goes above this amount.">
      <div className="space-y-4">
        <div className="flex flex-wrap gap-2" role="group" aria-label="Budget presets">
          {BUDGET_PRESETS.map((b) => (
            <Chip key={b} selected={draft.budget === String(b)} onClick={() => update({ budget: String(b) })}>₹{b}</Chip>
          ))}
        </div>
        <Input label="Or enter your own (₹)" inputMode="numeric" value={draft.budget} error={errors.default_budget}
          onChange={(e) => update({ budget: e.target.value.replace(/\D/g, "") })} />
      </div>
    </Section>
  );
}
