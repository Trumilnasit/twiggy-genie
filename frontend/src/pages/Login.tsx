import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Mail } from "lucide-react";
import { ApiError } from "../api/client";
import { friendlyError } from "../api/errors";
import { useAuth, type QuickProfile } from "../auth/AuthContext";
import { emailValid } from "../auth/validation";
import { Button, Input } from "../ui";
import { AuthLayout } from "./AuthLayout";
import { DemoProfiles } from "./DemoProfiles";

export default function Login() {
  const { token, login, quickStart } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: { pathname: string } } | null)?.from?.pathname ?? "/chat";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ email?: string; password?: string; form?: string }>({});
  const [busy, setBusy] = useState(false);

  if (token) return <Navigate to={from} replace />;

  const run = async (action: () => Promise<void>) => {
    setErrors({});
    setBusy(true);
    try {
      await action();
      navigate(from, { replace: true });
    } catch (e) {
      const wrongCredentials = e instanceof ApiError && e.status === 401;
      setErrors({ form: wrongCredentials ? "Incorrect email or password." : friendlyError(e) });
    } finally {
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const next = {
      email: emailValid(email) ? undefined : "Enter a valid email address.",
      password: password ? undefined : "Enter your password.",
    };
    setErrors(next);
    if (!next.email && !next.password) run(() => login(email.trim(), password));
  };

  return (
    <AuthLayout>
      <div>
        <h1 className="text-3xl font-bold">Welcome back</h1>
        <p className="mt-1 text-stone-500">Sign in to keep ordering with Genie.</p>
      </div>
      <form onSubmit={submit} noValidate className="space-y-4" aria-label="Sign in">
        <Input label="Email" type="email" icon={Mail} autoComplete="email" placeholder="you@example.com" value={email} error={errors.email} onChange={(e) => setEmail(e.target.value)} />
        <Input label="Password" type="password" autoComplete="current-password" value={password} error={errors.password} onChange={(e) => setPassword(e.target.value)} />
        {errors.form && <p role="alert" className="rounded-control bg-red-50 px-3 py-2 text-sm text-red-700">{errors.form}</p>}
        <Button type="submit" size="lg" className="w-full" loading={busy}>Sign in</Button>
        <p className="text-center text-sm text-stone-600">
          New to Twiggy? <Link to="/register" state={location.state} className="font-medium text-brand-700 underline">Create an account</Link>
        </p>
      </form>
      <DemoProfiles busy={busy} onPick={(p: QuickProfile) => run(() => quickStart(p))} />
    </AuthLayout>
  );
}
