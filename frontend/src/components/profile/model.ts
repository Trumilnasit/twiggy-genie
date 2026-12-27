import type { User } from "../../api/client";
import { BUDGET_MAX, BUDGET_MIN, budgetValue, type OnboardingDraft } from "../../onboarding/model";
/** Error messages keyed by the API's field names (name, address_line, default_budget, ...). */
export type Errors = Record<string, string>;
export type Update = (patch: Partial<OnboardingDraft>) => void;
export interface SectionProps {
  draft: OnboardingDraft;
  update: Update;
  errors: Errors;
}
export const ERROR_KEY: Record<keyof OnboardingDraft, string> = {
  name: "name", diet: "diet", allergens: "allergens", noAllergies: "allergens", city: "city",
  neighbourhood: "neighbourhood", addressLine: "address_line", budget: "default_budget",
};
export const draftFromUser = (u: User): OnboardingDraft => ({
  name: u.name ?? "",
  diet: u.diet,
  allergens: [...u.allergens],
  noAllergies: false,
  city: u.city,
  neighbourhood: u.neighbourhood,
  addressLine: u.address_line ?? "",
  budget: u.default_budget == null ? "" : String(u.default_budget),
});
const snapshot = (d: OnboardingDraft) =>
  JSON.stringify([d.name.trim(), d.diet, [...d.allergens].sort(), d.city, d.neighbourhood, d.addressLine.trim(), d.budget.trim()]);
export const isSame = (a: OnboardingDraft, b: OnboardingDraft) => snapshot(a) === snapshot(b);
export function validate(d: OnboardingDraft): Errors {
  const errors: Errors = {};
  const name = d.name.trim().length;
  if (name < 2 || name > 80) errors.name = "Enter your name (2 to 80 characters).";
  if (!d.neighbourhood) errors.neighbourhood = "Choose your neighbourhood.";
  const address = d.addressLine.trim().length;
  if (address > 200) errors.address_line = "Keep the address under 200 characters.";
  else if (address > 0 && address < 5) errors.address_line = "Add your flat or house number and street.";
  const budget = budgetValue(d.budget);
  if (d.budget !== "" && !(budget >= BUDGET_MIN && budget <= BUDGET_MAX)) {
    errors.default_budget = `Enter a budget between ₹${BUDGET_MIN} and ₹${BUDGET_MAX.toLocaleString("en-IN")}.`;
  }
  return errors;
}
export const toPayload = (d: OnboardingDraft) => ({
  name: d.name.trim(),
  diet: d.diet,
  allergens: d.allergens,
  city: d.city,
  neighbourhood: d.neighbourhood,
  address_line: d.addressLine.trim(),
  default_budget: d.budget === "" ? null : budgetValue(d.budget),
});
