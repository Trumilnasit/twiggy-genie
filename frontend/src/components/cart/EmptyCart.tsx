import { Link } from "react-router-dom";
import { ShoppingBag } from "lucide-react";
import { Button, EmptyState } from "../../ui";

export function EmptyCart({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <EmptyState
      icon={ShoppingBag}
      title="Your cart is empty"
      description="Browse restaurants or tell Genie what you're craving."
      action={
        <div className="flex flex-wrap justify-center gap-2">
          <Link to="/browse" onClick={onNavigate}><Button>Browse restaurants</Button></Link>
          <Link to="/chat" onClick={onNavigate}><Button variant="secondary">Ask Genie</Button></Link>
        </div>
      }
    />
  );
}
