import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { friendlyError } from "../api/errors";
import { useAuth } from "../auth/AuthContext";
import { initialDraft, profilePayload, validateStep, type OnboardingDraft } from "../onboarding/model";
import { AddressStep, AllergyStep, BudgetStep, DietStep, NameStep, StepHeader } from "../onboarding/steps";
import { Button, Card, Logo, ProgressBar, useToast } from "../ui";

const LAST_STEP = 4;
const TITLES = [
  ["About you", "Let's get you set up. It only takes a minute."],
  ["How do you eat?", "Genie only shows dishes that match your diet."],
  ["Any allergies?", "Pick everything you need to avoid."],
  ["Where should we deliver?", "Choose your city and neighbourhood, then add your address."],
  ["Your usual budget", "Review your choices and set a budget to start with."],
];

export default function Onboarding() {
  const { user, refreshProfile } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [draft, setDraft] = useState<OnboardingDraft>(() => initialDraft(user!));
  const [step, setStep] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const update = (patch: Partial<OnboardingDraft>) => {
    setDraft((d) => ({ ...d, ...patch }));
    setError(null);
  };
  const firstName = (user!.name || draft.name).trim().split(/\s+/)[0] ?? "";
  const [, subtitle] = TITLES[step];
  const title = step === 0 ? `Welcome, ${firstName}` : TITLES[step][0];

  const finish = async () => {
    setSaving(true);
    try {
      await api.put("/api/profile", profilePayload(draft));
      toast(`You're all set, ${draft.name.trim().split(/\s+/)[0]}. Tell Genie what you're craving.`, "success");
      await refreshProfile();
      navigate("/chat", { replace: true });
    } catch (e) {
      setError(friendlyError(e, "We couldn't save your details. Please try again."));
    } finally {
      setSaving(false);
    }
  };

  const next = () => {
    const problem = validateStep(step, draft);
    if (problem) return setError(problem);
    if (step === LAST_STEP) return void finish();
    setStep(step + 1);
  };
  const goTo = (target: number) => { setError(null); setStep(target); };

  return (
    <div className="min-h-screen bg-gradient-to-b from-brand-50 to-stone-50">
      <header className="mx-auto flex max-w-2xl items-center justify-between gap-6 px-4 py-6">
        <Logo />
        <div className="flex-1 sm:max-w-xs">
          <p className="mb-1 text-right text-xs font-medium text-stone-500">Step {step + 1} of {LAST_STEP + 1}</p>
          <ProgressBar value={step + 1} max={LAST_STEP + 1} label="Onboarding progress" />
        </div>
      </header>
      <main className="mx-auto max-w-2xl px-4 pb-12">
        <Card className="animate-rise p-6 sm:p-8" key={step}>
          <StepHeader title={title} subtitle={subtitle} />
          {step === 0 && <NameStep draft={draft} update={update} />}
          {step === 1 && <DietStep draft={draft} update={update} />}
          {step === 2 && <AllergyStep draft={draft} update={update} />}
          {step === 3 && <AddressStep draft={draft} update={update} />}
          {step === 4 && <BudgetStep draft={draft} update={update} goTo={goTo} />}
          {error && <p role="alert" className="mt-5 rounded-control bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <div className="mt-8 flex items-center justify-between">
            <Button variant="ghost" onClick={() => goTo(step - 1)} className={step === 0 ? "invisible" : ""}>Back</Button>
            <Button onClick={next} loading={saving}>{step === LAST_STEP ? "Finish" : "Continue"}</Button>
          </div>
        </Card>
      </main>
    </div>
  );
}
