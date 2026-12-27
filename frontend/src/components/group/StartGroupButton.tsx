import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Users } from "lucide-react";
import { friendlyError } from "../../api/errors";
import { Button, useToast } from "../../ui";
import { groupApi } from "./api";

/** Starts (or reopens) a group order for a restaurant and opens it. Without a restaurant, the cart's one is used. */
export default function StartGroupButton({ restaurantId, className, onStarted, label = "Order with friends", variant = "secondary" }:
  { restaurantId?: string; className?: string; onStarted?: () => void; label?: string; variant?: "secondary" | "ghost" }) {
  const navigate = useNavigate();
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  async function start() {
    setBusy(true);
    try {
      const group = await groupApi.start(restaurantId);
      onStarted?.();
      navigate(`/group/${group.id}`);
    } catch (e) {
      toast(friendlyError(e, "We couldn't start a group order. Please try again."), "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Button variant={variant} size="sm" onClick={start} loading={busy} className={className}>
      <Users className="size-4" aria-hidden />{label}
    </Button>
  );
}
