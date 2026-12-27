import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { AlertCircle, ShieldCheck, Users } from "lucide-react";
import { friendlyError } from "../api/errors";
import { needsOnboarding, useAuth } from "../auth/AuthContext";
import { Button, Card, Logo, Spinner } from "../ui";
import { groupApi, pendingInvite, type InviteInfo } from "../components/group/api";

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen place-items-center bg-gradient-to-b from-brand-50 to-stone-50 p-4">
      <div className="w-full max-w-md space-y-6">
        <div className="flex justify-center"><Logo /></div>
        {children}
      </div>
    </div>
  );
}

function Problem({ title, text }: { title: string; text: string }) {
  return (
    <Card role="alert" className="space-y-3 p-6 text-center">
      <AlertCircle className="mx-auto size-8 text-red-500" aria-hidden />
      <h1 className="text-lg font-semibold">{title}</h1>
      <p className="text-sm text-stone-600">{text}</p>
      <Link to="/browse"><Button variant="secondary">Order on your own</Button></Link>
    </Card>
  );
}

/** Public invite page. Signed-out friends see who invited them; signed-in friends are joined and sent to the group. */
export default function JoinGroup() {
  const { code = "" } = useParams();
  const { token, user, loading } = useAuth();
  const navigate = useNavigate();
  const [info, setInfo] = useState<InviteInfo | null>(null);
  const [problem, setProblem] = useState("");
  const joining = useRef(false);
  const ready = !!token && !!user && !loading && !needsOnboarding(user);

  useEffect(() => {
    groupApi.invite(code).then(setInfo).catch((e) => setProblem(friendlyError(e, "This invite link is not valid.")));
  }, [code]);

  useEffect(() => {
    if (!ready || !info || info.status !== "OPEN" || joining.current) return;
    joining.current = true;
    groupApi.join(code)
      .then((g) => { pendingInvite.clear(); navigate(`/group/${g.id}`, { replace: true }); })
      .catch((e) => { pendingInvite.clear(); setProblem(friendlyError(e, "We couldn't add you to this group order.")); });
  }, [ready, info, code, navigate]);

  if (token && user && needsOnboarding(user)) {
    pendingInvite.set(code);
    return <Navigate to="/welcome" replace />;
  }
  if (problem) return <Shell><Problem title="This invite can't be used" text={problem} /></Shell>;
  if (!info) return <Shell><div className="flex justify-center"><Spinner label="Opening invite" /></div></Shell>;
  if (info.status !== "OPEN") {
    const text = info.status === "EXPIRED" ? "This group order has expired." : "This group order is no longer taking picks.";
    return <Shell><Problem title="This invite has closed" text={`${text} Ask ${info.host_name} to start a new one.`} /></Shell>;
  }
  if (token) return <Shell><div className="flex justify-center"><Spinner label="Joining group order" /></div></Shell>;

  const back = { from: { pathname: `/join/${code}` } };
  const remember = () => pendingInvite.set(code);
  return (
    <Shell>
      <Card className="space-y-5 p-6 text-center">
        <span className="mx-auto grid size-14 place-items-center rounded-full bg-brand-50 text-brand-600"><Users className="size-7" aria-hidden /></span>
        <div className="space-y-1">
          <h1 className="text-xl font-bold text-stone-900">{info.host_name} invited you to a group order</h1>
          <p className="text-sm text-stone-600">from <span className="font-semibold">{info.restaurant.name}</span></p>
        </div>
        <p className="flex items-start gap-2 rounded-control bg-green-50 px-3 py-2 text-left text-sm text-green-900">
          <ShieldCheck className="mt-0.5 size-4 shrink-0" aria-hidden />
          Sign in to add your own food. Dishes that don't suit your diet or allergies are clearly marked and can't be added.
        </p>
        <div className="flex flex-col gap-2">
          <Link to="/login" state={back} onClick={remember}><Button className="w-full" size="lg">Sign in</Button></Link>
          <Link to="/register" state={back} onClick={remember}><Button className="w-full" variant="secondary">Create account</Button></Link>
        </div>
      </Card>
    </Shell>
  );
}
