import { RotateCcw } from "lucide-react";
import { Badge, Button, Card } from "../../ui";
import { formatDate, itemsSummary, restaurantName, rupees, shortId, type HistoryOrder } from "./model";
export function HistoryCard({ order, busy, onReorder }: { order: HistoryOrder; busy: boolean; onReorder: () => void }) {
  const delivered = order.status === "DELIVERED";
  return (
    <Card className="flex flex-wrap items-center gap-x-4 gap-y-3 p-4">
      <div className="min-w-0 flex-1 basis-56">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="font-semibold text-stone-900">{restaurantName(order)}</h3>
          <Badge tone={delivered ? "success" : "neutral"}>{delivered ? "Delivered" : "Cancelled"}</Badge>
        </div>
        <p className="text-xs text-stone-500">{formatDate(order.placed_at)} · {shortId(order.order_id)}</p>
        <p className="mt-1 truncate text-sm text-stone-600">{itemsSummary(order.items) || "\u00a0"}</p>
      </div>
      <p className="text-lg font-semibold text-stone-900">{rupees(order.total)}</p>
      <Button variant="secondary" size="sm" loading={busy} disabled={!order.items?.length} onClick={onReorder}>
        <RotateCcw className="size-4" aria-hidden />Order again
      </Button>
    </Card>
  );
}
