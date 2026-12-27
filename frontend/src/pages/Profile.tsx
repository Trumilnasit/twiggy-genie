import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { Code2, LogOut, User as UserIcon } from "lucide-react";
import { api } from "../api/client";
import { errorField, friendlyError } from "../api/errors";
import { useAuth } from "../auth/AuthContext";
import { BudgetSection } from "../components/profile/BudgetSection";
import { DeliverySection } from "../components/profile/DeliverySection";
import { FoodSection } from "../components/profile/FoodSection";
import { ProfileHeader } from "../components/profile/ProfileHeader";
import { SaveBar } from "../components/profile/SaveBar";
import { Section } from "../components/profile/Section";
import { ERROR_KEY, draftFromUser, isSame, toPayload, validate, type Errors, type Update } from "../components/profile/model";
import { Button, Input, PageHeader, useToast } from "../ui";
export default function Profile() {
  const { user, refreshProfile, signOut } = useAuth();
  const toast = useToast();
  const [saved, setSaved] = useState(() => draftFromUser(user!));
  const [draft, setDraft] = useState(saved);
  const [errors, setErrors] = useState<Errors>({});
  const [saving, setSaving] = useState(false);
  const dirty = !isSame(draft, saved);
  const update = useCallback<Update>((patch) => {
    setDraft((d) => ({ ...d, ...patch }));
    setErrors((cur) => {
      const keys = Object.keys(patch).map((k) => ERROR_KEY[k as keyof typeof ERROR_KEY]);
      return keys.some((k) => cur[k]) ? Object.fromEntries(Object.entries(cur).filter(([k]) => !keys.includes(k))) : cur;
    });
  }, []);
  const discard = () => { setDraft(saved); setErrors({}); };
  async function save() {
    const problems = validate(draft);
    setErrors(problems);
    if (Object.keys(problems).length > 0) return;
    setSaving(true);
    try {
      await api.put("/api/profile", toPayload(draft));
      setSaved(draft);
      await refreshProfile();
      toast("Profile saved. Genie will use your new details right away.", "success");
    } catch (e) {
      const field = errorField(e);
      if (field) setErrors({ [field]: friendlyError(e) });
      else toast(friendlyError(e, "We couldn't save your profile. Please try again."), "error");
    } finally {
      setSaving(false);
    }
  }
  const section = { draft, update, errors };
  return (
    <div className="mx-auto max-w-2xl space-y-5 p-4 lg:p-6">
      <PageHeader title="Profile" description="Your details, delivery address and food preferences." />
      <ProfileHeader user={user!} />
      <Section icon={UserIcon} title="Personal" description="How Genie greets you.">
        <Input label="Full name" autoComplete="name" value={draft.name} error={errors.name} onChange={(e) => update({ name: e.target.value })} />
      </Section>
      <DeliverySection {...section} />
      <FoodSection {...section} />
      <BudgetSection {...section} />
      <Section icon={Code2} title="For developers" description="Optional. Most people never need this.">
        <Link to="/connect" className="text-sm font-medium text-brand-700 underline-offset-2 hover:underline">Use Twiggy from an AI assistant (MCP)</Link>
      </Section>
      <Section icon={LogOut} title="Sign out" description="You will need your email and password to sign back in.">
        <Button variant="secondary" onClick={signOut}>Sign out</Button>
      </Section>
      {dirty && <SaveBar saving={saving} onSave={() => void save()} onDiscard={discard} />}
    </div>
  );
}
