import { Eye, MapPinned, Search, ShoppingCart, ShoppingBasket, Utensils, XCircle, CheckCircle2, type LucideIcon } from "lucide-react";
import { Card } from "../../ui";
const TOOLS: { name: string; icon: LucideIcon; text: string }[] = [
  { name: "search_restaurants", icon: Search, text: "Find restaurants and dishes that match your taste, budget and delivery time." },
  { name: "get_menu", icon: Utensils, text: "Open a restaurant's menu, with unsafe dishes clearly marked." },
  { name: "add_to_cart", icon: ShoppingCart, text: "Put dishes in your cart, or change quantities." },
  { name: "view_cart", icon: ShoppingBasket, text: "Check what is in your cart and the total." },
  { name: "preview_order", icon: Eye, text: "See the full order and any warnings before anything is placed." },
  { name: "place_order", icon: CheckCircle2, text: "Place the order, only after a preview. Your client asks you to approve it." },
  { name: "track_order", icon: MapPinned, text: "See where your order is and when it arrives." },
  { name: "cancel_order", icon: XCircle, text: "Cancel an order that is not out for delivery yet." },
];
export function ToolList() {
  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-base font-semibold text-stone-900">What can the assistant do?</h2>
      <p className="mb-4 text-sm text-stone-500">Your assistant gets these eight abilities. Your allergies, diet and address always apply, whoever asks.</p>
      <ul className="grid gap-3 sm:grid-cols-2">
        {TOOLS.map(({ name, icon: Icon, text }) => (
          <li key={name} className="flex items-start gap-3 rounded-control bg-stone-50 p-3">
            <Icon className="mt-0.5 size-5 shrink-0 text-brand-600" aria-hidden />
            <div>
              <p className="text-sm font-medium text-stone-900">{name}</p>
              <p className="text-sm text-stone-600">{text}</p>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}
