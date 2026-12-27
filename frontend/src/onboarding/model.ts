import type { Diet, User } from "../api/client";

export interface OnboardingDraft {
  name: string;
  diet: Diet | null;
  allergens: string[];
  noAllergies: boolean;
  city: string | null;
  neighbourhood: string | null;
  addressLine: string;
  budget: string;
}

export const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];
export const BUDGET_PRESETS = [300, 500, 800, 1000];
export const BUDGET_MIN = 100;
export const BUDGET_MAX = 100000;

export const initialDraft = (user: User): OnboardingDraft => ({
  name: user.name ?? "",
  diet: null,
  allergens: [],
  noAllergies: false,
  city: null,
  neighbourhood: null,
  addressLine: "",
  budget: "",
});

export const budgetValue = (budget: string) => (/^\d+$/.test(budget) ? Number(budget) : NaN);

/** Returns an error message for the step, or null when it can continue. */
export function validateStep(step: number, d: OnboardingDraft): string | null {
  switch (step) {
    case 0: return d.name.trim().length >= 2 ? null : "Please enter your name.";
    case 1: return d.diet ? null : "Choose how you eat so Genie can filter dishes.";
    case 2: return d.allergens.length > 0 || d.noAllergies ? null : "Select your allergies, or choose “No allergies”.";
    case 3:
      if (!d.city) return "Choose your city.";
      if (!d.neighbourhood) return "Choose your neighbourhood.";
      return d.addressLine.trim().length >= 5 ? null : "Add your flat or house number and street.";
    case 4: {
      const n = budgetValue(d.budget);
      return n >= BUDGET_MIN && n <= BUDGET_MAX ? null : `Enter a budget between ₹${BUDGET_MIN} and ₹${BUDGET_MAX.toLocaleString("en-IN")}.`;
    }
    default: return null;
  }
}

export const profilePayload = (d: OnboardingDraft) => ({
  name: d.name.trim(),
  diet: d.diet,
  allergens: d.allergens,
  city: d.city,
  neighbourhood: d.neighbourhood,
  address_line: d.addressLine.trim(),
  default_budget: budgetValue(d.budget),
  onboarded: true,
});
