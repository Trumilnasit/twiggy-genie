import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Mail, User } from "lucide-react";
import { friendlyError, errorField } from "../api/errors";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { PasswordStrength } from "../auth/PasswordStrength";
import { emailValid, nameValid, passwordValid } from "../auth/validation";
import { Button, Input } from "../ui";
import { AuthLayout } from "./AuthLayout";

type Field = "name" | "email" | "password" | "confirm_password";

export default function Register() {
  const { token, signup } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm_password: "" });
  const [touched, setTouched] = useState<Partial<Record<Field, boolean>>>({});
  const [serverErrors, setServerErrors] = useState<Partial<Record<Field | "form", string>>>({});
  const [busy, setBusy] = useState(false);

  if (token && !busy) return <Navigate to="/welcome" replace />;

  const mismatch = form.confirm_password !== "" && form.confirm_password !== form.password;
  const valid = nameValid(form.name) && emailValid(form.email) && passwordValid(form.password) && form.password === form.confirm_password;

  const set = (field: Field) => (e: { target: { value: string } }) => {
    setForm((f) => ({ ...f, [field]: e.target.value }));
    setServerErrors((s) => ({ ...s, [field]: undefined }));
  };
  const blur = (field: Field) => () => setTouched((t) => ({ ...t, [field]: true }));

  const clientError = {
    name: touched.name && !nameValid(form.name) ? "Please enter your full name." : undefined,
    email: touched.email && !emailValid(form.email) ? "Enter a valid email address." : undefined,
    password: undefined,
    confirm_password: mismatch ? "Passwords don't match." : undefined,
  };
  const errorFor = (f: Field) => serverErrors[f] ?? clientError[f];

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!valid) return;
    setServerErrors({});
    setBusy(true);
    try {
      await signup({ ...form, name: form.name.trim(), email: form.email.trim() });
      navigate("/welcome", { replace: true });
    } catch (err) {
      const field = errorField(err) as Field | null;
      if (err instanceof ApiError && err.code === "EMAIL_TAKEN") {
        setServerErrors({ email: "An account with this email already exists. Try signing in instead." });
      } else if (field && field in form) {
        setServerErrors({ [field]: friendlyError(err) });
      } else {
        setServerErrors({ form: friendlyError(err) });
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout>
      <div>
        <h1 className="text-3xl font-bold">Create your account</h1>
        <p className="mt-1 text-stone-500">It takes a minute. Next, we'll set up your food preferences.</p>
      </div>
      <form onSubmit={submit} noValidate className="space-y-4" aria-label="Create account">
        <Input label="Full name" icon={User} autoComplete="name" value={form.name} error={errorFor("name")} onChange={set("name")} onBlur={blur("name")} />
        <Input label="Email" type="email" icon={Mail} autoComplete="email" placeholder="you@example.com" value={form.email} error={errorFor("email")} onChange={set("email")} onBlur={blur("email")} />
        <Input label="Password" type="password" autoComplete="new-password" value={form.password} error={errorFor("password")} onChange={set("password")} />
        <PasswordStrength password={form.password} />
        <Input
          label="Confirm password" type="password" autoComplete="new-password" value={form.confirm_password} error={errorFor("confirm_password")}
          hint={form.confirm_password && !mismatch ? <span className="text-green-700">Passwords match</span> : undefined}
          onChange={set("confirm_password")}
        />
        {serverErrors.form && <p role="alert" className="rounded-control bg-red-50 px-3 py-2 text-sm text-red-700">{serverErrors.form}</p>}
        <Button type="submit" size="lg" className="w-full" disabled={!valid} loading={busy}>Create account</Button>
        <p className="text-center text-sm text-stone-600">
          Already have an account? <Link to="/login" className="font-medium text-brand-700 underline">Sign in</Link>
        </p>
      </form>
    </AuthLayout>
  );
}
