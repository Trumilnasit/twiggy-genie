export const PASSWORD_RULES = [
  { id: "length", label: "At least 8 characters", test: (p: string) => p.length >= 8 },
  { id: "letter", label: "Contains a letter", test: (p: string) => /[A-Za-z]/.test(p) },
  { id: "digit", label: "Contains a number", test: (p: string) => /\d/.test(p) },
];

export const passwordValid = (p: string) => PASSWORD_RULES.every((r) => r.test(p));

/** 0-4: weak/fair while a rule is missing, good once all pass, strong with extra length or a symbol. */
export function passwordStrength(p: string): number {
  if (!p) return 0;
  const passed = PASSWORD_RULES.filter((r) => r.test(p)).length;
  if (passed < PASSWORD_RULES.length) return passed === 2 ? 2 : 1;
  return p.length >= 12 || /[^A-Za-z0-9]/.test(p) ? 4 : 3;
}

export const STRENGTH_LABELS = ["", "Weak", "Fair", "Good", "Strong"];

export const emailValid = (e: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e.trim());
export const nameValid = (n: string) => n.trim().length >= 2;
