import { useCallback, useEffect, useState } from "react";
import { KeyRound, TriangleAlert } from "lucide-react";
import { api } from "../../api/client";
import { friendlyError } from "../../api/errors";
import type { CreatedToken, PersonalToken } from "../../api/extra";
import { Badge, Button, Input, Modal, Skeleton, useToast } from "../../ui";
import { CopyButton } from "./CodeBlock";
const LABELS_KEY = "twiggy_token_labels";
const readLabels = (): Record<string, string> => {
  try { return JSON.parse(localStorage.getItem(LABELS_KEY) ?? "{}"); } catch { return {}; }
};
const status = (t: PersonalToken) => (t.revoked ? "Revoked" : new Date(t.expires_at) < new Date() ? "Expired" : "Active");
const expiry = (iso: string) => new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
/** Generate, show once, list and revoke personal tokens. Labels are a convenience kept only in this browser. */
export function TokenManager({ created, onCreated }: { created: CreatedToken | null; onCreated: (t: CreatedToken | null) => void }) {
  const toast = useToast();
  const [tokens, setTokens] = useState<PersonalToken[] | null>(null);
  const [labels, setLabels] = useState(readLabels);
  const [label, setLabel] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [revoking, setRevoking] = useState<PersonalToken | null>(null);
  const load = useCallback(async () => {
    try {
      setTokens((await api.get<{ tokens: PersonalToken[] }>("/api/tokens")).tokens);
    } catch (e) {
      setError(friendlyError(e, "We couldn't load your tokens."));
      setTokens([]);
    }
  }, []);
  useEffect(() => { void load(); }, [load]);
  async function generate() {
    setBusy(true);
    try {
      const token = await api.post<CreatedToken>("/api/tokens");
      if (label.trim()) {
        const next = { ...labels, [token.id]: label.trim() };
        setLabels(next);
        localStorage.setItem(LABELS_KEY, JSON.stringify(next));
      }
      setLabel("");
      setError("");
      onCreated(token);
      await load();
    } catch (e) {
      setError(friendlyError(e, "We couldn't create a token."));
    } finally {
      setBusy(false);
    }
  }
  async function revoke() {
    if (!revoking) return;
    try {
      await api.delete(`/api/tokens/${revoking.id}`);
      if (created?.id === revoking.id) onCreated(null);
      toast("Token revoked.", "success");
      setRevoking(null);
      await load();
    } catch (e) {
      setError(friendlyError(e, "We couldn't revoke this token."));
      setRevoking(null);
    }
  }
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-48 flex-1"><Input label="Label (optional)" placeholder="e.g. Claude on my laptop" maxLength={40} value={label} onChange={(e) => setLabel(e.target.value)} hint="Only saved in this browser, to help you tell tokens apart." /></div>
        <Button loading={busy} onClick={() => void generate()}><KeyRound className="size-4" aria-hidden />Generate token</Button>
      </div>
      {error && <p role="alert" className="rounded-control bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {created && (
        <div role="status" className="space-y-2 rounded-control border border-amber-300 bg-amber-50 p-4">
          <p className="flex items-center gap-2 text-sm font-semibold text-amber-900"><TriangleAlert className="size-4" aria-hidden />Copy this token now. It is shown only once.</p>
          <div className="flex flex-wrap items-center gap-2">
            <code data-testid="new-token" className="min-w-0 flex-1 break-all rounded bg-white px-2 py-1.5 text-xs text-stone-900">{created.token}</code>
            <CopyButton text={created.token} label="Copy token" />
          </div>
          <Button variant="ghost" size="sm" onClick={() => onCreated(null)}>I've saved it</Button>
        </div>
      )}
      <div>
        <h3 className="mb-2 text-sm font-medium text-stone-700">Your tokens</h3>
        {tokens === null && <Skeleton className="h-14" />}
        {tokens?.length === 0 && <p className="text-sm text-stone-500">No tokens yet. Generate one to get started.</p>}
        <ul className="divide-y divide-stone-100 rounded-control border border-stone-200">
          {tokens?.map((t) => {
            const s = status(t);
            return (
              <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
                <div className="min-w-0">
                  <p className="truncate font-medium text-stone-900">{labels[t.id] ?? "Personal token"} <span className="font-normal text-stone-400">· {t.id.slice(0, 8)}</span></p>
                  <p className="text-xs text-stone-500">{t.created_at ? `Created ${expiry(t.created_at)} · ` : ""}{s === "Active" ? "Expires" : "Expired"} {expiry(t.expires_at)}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={s === "Active" ? "success" : "neutral"}>{s}</Badge>
                  {s === "Active" && <Button variant="secondary" size="sm" aria-label={`Revoke ${labels[t.id] ?? t.id.slice(0, 8)}`} onClick={() => setRevoking(t)}>Revoke</Button>}
                </div>
              </li>
            );
          })}
        </ul>
      </div>
      <Modal open={revoking !== null} onClose={() => setRevoking(null)} title="Revoke this token?">
        <p className="text-sm text-stone-600">Any assistant using it stops working straight away. This can't be undone.</p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setRevoking(null)}>Keep token</Button>
          <Button variant="danger" onClick={() => void revoke()}>Revoke token</Button>
        </div>
      </Modal>
    </div>
  );
}
