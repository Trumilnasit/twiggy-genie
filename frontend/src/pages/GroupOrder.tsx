import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ChevronLeft, Clock, Users } from "lucide-react";
import { friendlyError } from "../api/errors";
import { Badge, Button, Card, EmptyState, Skeleton, useToast } from "../ui";
import { OrderSuccess } from "../components/cart/OrderSuccess";
import AddItemsPanel from "../components/group/AddItemsPanel";
import GroupCheckout from "../components/group/GroupCheckout";
import MemberList from "../components/group/MemberList";
import ShareCard from "../components/group/ShareCard";
import { groupApi, timeLeft, type Group, type GroupStatus, type PlacedGroupOrder } from "../components/group/api";

const POLL_MS = 5000;
const LIVE: GroupStatus[] = ["OPEN", "LOCKED"];
const STATUS: Record<GroupStatus, { label: string; tone: "success" | "warning" | "brand" | "neutral" | "danger" }> = {
  OPEN: { label: "Open for picks", tone: "success" },
  LOCKED: { label: "Host is checking out", tone: "warning" },
  ORDERED: { label: "Order placed", tone: "brand" },
  CANCELLED: { label: "Cancelled", tone: "neutral" },
  EXPIRED: { label: "Expired", tone: "danger" },
};

/** Friends' picks refresh every few seconds while the group is live and the tab is visible. */
function usePolling(id: string | undefined, active: boolean, onData: (g: Group) => void) {
  useEffect(() => {
    if (!id || !active) return;
    const tick = () => { if (!document.hidden) groupApi.get(id).then(onData).catch(() => {}); };
    const timer = setInterval(tick, POLL_MS);
    return () => clearInterval(timer);
  }, [id, active, onData]);
}

function Closed({ group }: { group: Group }) {
  const text = group.status === "ORDERED"
    ? `${group.host.name} placed the order. Enjoy your meal!`
    : group.status === "CANCELLED" ? "The host cancelled this group order." : "This group order has expired.";
  return <Card role="status" className="p-5 text-center text-sm text-stone-700">{text}</Card>;
}

export default function GroupOrder() {
  const { id } = useParams();
  const toast = useToast();
  const [group, setGroup] = useState<Group | null>(null);
  const [error, setError] = useState("");
  const [placed, setPlaced] = useState<PlacedGroupOrder | null>(null);
  const [busy, setBusy] = useState(false);
  const notify = useCallback((message: string) => toast(message, "error"), [toast]);
  const onData = useCallback((g: Group) => setGroup(g), []);

  useEffect(() => {
    setError("");
    groupApi.get(id ?? "").then(setGroup).catch((e) => setError(friendlyError(e, "We couldn't open this group order.")));
  }, [id]);
  usePolling(id, !!group && LIVE.includes(group.status), onData);

  async function run(action: () => Promise<Group>) {
    setBusy(true);
    try { setGroup(await action()); } catch (e) { notify(friendlyError(e)); } finally { setBusy(false); }
  }

  if (error) {
    return <div className="mx-auto max-w-3xl p-4"><EmptyState icon={AlertCircle} title="Group order not found" description={error} action={<Link to="/browse"><Button>Browse restaurants</Button></Link>} /></div>;
  }
  if (!group) return <div aria-busy="true" aria-label="Loading group order" className="mx-auto max-w-3xl space-y-3 p-4"><Skeleton className="h-28" /><Skeleton className="h-40" /></div>;
  if (placed) return <div className="mx-auto max-w-3xl p-4 sm:p-6"><OrderSuccess order={placed} /></div>;

  const status = STATUS[group.status];
  const open = group.status === "OPEN";
  const itemCount = group.members.reduce((n, m) => n + m.items.length, 0);

  return (
    <div className="mx-auto max-w-3xl space-y-4 px-4 pb-24 pt-4">
      <Link to={`/restaurants/${group.restaurant.id}`} className="inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline"><ChevronLeft className="size-4" aria-hidden />Back to menu</Link>
      <header className="space-y-2 rounded-card border border-stone-200 bg-white p-4 shadow-soft sm:p-5">
        <p className="flex items-center gap-2 text-sm font-medium text-brand-700"><Users className="size-4" aria-hidden />Group order</p>
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-2xl font-bold text-stone-900">{group.restaurant.name}</h1>
          <Badge tone={status.tone}>{status.label}</Badge>
        </div>
        <p className="flex flex-wrap items-center gap-x-3 text-sm text-stone-600">
          <span>Hosted by {group.is_host ? "you" : group.host.name}</span>
          {open && <span className="inline-flex items-center gap-1"><Clock className="size-4" aria-hidden />Open for another {timeLeft(group.expires_at)}</span>}
        </p>
      </header>

      {open && <ShareCard shareUrl={group.share_url} restaurantName={group.restaurant.name} />}
      {!LIVE.includes(group.status) && <Closed group={group} />}
      {group.status === "LOCKED" && !group.is_host && <Card role="status" className="p-4 text-sm text-stone-700">{group.host.name} is reviewing the order now. Picks are paused.</Card>}
      {group.status === "ORDERED" && group.is_host && group.order_id && <Link to="/orders" className="block"><Button className="w-full">Track order</Button></Link>}

      <MemberList group={group} editable={open}
        onRemoveItem={(memberId, dishId) => run(() => groupApi.removeItem(group.id, memberId, dishId))}
        onRemoveMember={(memberId) => run(() => groupApi.removeMember(group.id, memberId))} />

      {group.is_host && group.status === "LOCKED" && group.review && (
        <GroupCheckout group={group} review={group.review} onChange={setGroup} onPlaced={setPlaced} onError={notify} />
      )}
      {group.is_host && open && (
        <div className="flex flex-wrap justify-between gap-2">
          <Button variant="ghost" onClick={() => run(() => groupApi.cancel(group.id))} disabled={busy}>Cancel group order</Button>
          <Button onClick={() => run(() => groupApi.checkout(group.id))} loading={busy} disabled={itemCount === 0}>Checkout group order</Button>
        </div>
      )}
      {open && <AddItemsPanel group={group} onChange={setGroup} onError={notify} />}
    </div>
  );
}
