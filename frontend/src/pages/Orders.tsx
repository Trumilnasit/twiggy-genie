import { useState } from "react";
import { Link } from "react-router-dom";
import { PackageOpen, ReceiptText } from "lucide-react";
import { Tabs } from "../components/common/Tabs";
import { ActiveOrderCard } from "../components/orders/ActiveOrderCard";
import { CancelDialog } from "../components/orders/CancelDialog";
import { HistoryCard } from "../components/orders/HistoryCard";
import { ReorderDialog } from "../components/orders/ReorderDialog";
import { useOrders } from "../components/orders/useOrders";
import { useReorder } from "../components/orders/useReorder";
import { Button, EmptyState, PageHeader, Skeleton } from "../ui";
export default function Orders() {
  const { active, history, loaded, error, reload } = useOrders();
  const reorder = useReorder();
  const [tab, setTab] = useState("active");
  const [cancelId, setCancelId] = useState<string | null>(null);
  const cancelling = active.find((o) => o.order_id === cancelId) ?? null;
  const noOrders = loaded && !error && active.length === 0 && history.length === 0;
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-4 lg:p-6">
      <PageHeader title="Orders" description="Track what's on the way and order your favourites again." />
      <Tabs label="Orders" value={tab} onChange={setTab} tabs={[{ id: "active", label: "Active", badge: active.length }, { id: "history", label: "History" }]} />
      {error && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-control bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}<Button size="sm" variant="secondary" onClick={() => void reload()}>Try again</Button>
        </div>
      )}
      {!loaded && <div className="space-y-3" aria-label="Loading orders"><Skeleton className="h-64" /><Skeleton className="h-24" /></div>}
      {noOrders && (
        <EmptyState icon={ReceiptText} title="No orders yet" description="Ask Genie for something tasty or browse restaurants. Your orders will show up here."
          action={<div className="flex gap-2"><Link to="/chat"><Button>Ask Genie</Button></Link><Link to="/browse"><Button variant="secondary">Browse restaurants</Button></Link></div>} />
      )}
      {loaded && !noOrders && tab === "active" && (
        <div role="tabpanel" aria-labelledby="tab-active" className="space-y-4">
          {active.map((o) => <ActiveOrderCard key={o.order_id} order={o} onCancel={() => setCancelId(o.order_id)} />)}
          {active.length === 0 && !error && (
            <EmptyState icon={PackageOpen} title="Nothing on the way" description="Place an order and you can follow it here, step by step."
              action={<Button variant="secondary" onClick={() => setTab("history")}>See past orders</Button>} />
          )}
        </div>
      )}
      {loaded && !noOrders && tab === "history" && (
        <div role="tabpanel" aria-labelledby="tab-history" className="space-y-3">
          {history.map((o) => <HistoryCard key={o.order_id} order={o} busy={reorder.busyId === o.order_id} onReorder={() => void reorder.reorder(o)} />)}
          {history.length === 0 && <EmptyState icon={ReceiptText} title="No past orders" description="Delivered and cancelled orders will be listed here." />}
        </div>
      )}
      <CancelDialog order={cancelling} onClose={() => setCancelId(null)} onDone={() => void reload()} />
      <ReorderDialog dialog={reorder.dialog} onClose={reorder.close}
        onReplace={() => reorder.dialog?.kind === "conflict" && void reorder.reorder(reorder.dialog.order, true)} />
    </div>
  );
}
