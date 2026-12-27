import { Link } from "react-router-dom";
import { MapPin } from "lucide-react";
import { useAuth } from "../../auth/AuthContext";

/** Delivery address comes only from the profile; the name is the account holder's. */
export function DeliveryAddress({ address, onNavigate }: { address?: string; onNavigate?: () => void }) {
  const { user } = useAuth();
  return (
    <div className="flex items-start gap-3 text-sm">
      <MapPin className="mt-0.5 size-5 shrink-0 text-brand-600" aria-hidden />
      <div className="min-w-0 flex-1">
        <p className="font-medium text-stone-900">Deliver to {user?.name || "you"}</p>
        <p className="text-stone-600">{address ?? user?.address}</p>
      </div>
      <Link to="/profile" onClick={onNavigate} className="font-medium text-brand-700 hover:underline">Change</Link>
    </div>
  );
}
