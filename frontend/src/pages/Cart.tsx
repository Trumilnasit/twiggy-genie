import { useState } from "react";
import { Link } from "react-router-dom";
import { Trash2 } from "lucide-react";
import { useCart } from "../cart/CartContext";
import { CartLines } from "../components/cart/CartLines";
import { CartSummary } from "../components/cart/CartSummary";
import { EmptyCart } from "../components/cart/EmptyCart";
import { Button, Card, Modal, PageHeader, Skeleton } from "../ui";

export default function CartPage() {
  const { cart, loading, clear } = useCart();
  const [confirmClear, setConfirmClear] = useState(false);

  if (loading && !cart) return <div className="mx-auto max-w-4xl p-4 sm:p-6"><Skeleton className="h-64" /></div>;
  if (!cart || cart.lines.length === 0) {
    return <div className="mx-auto max-w-2xl p-4 sm:p-6"><PageHeader title="Your cart" /><EmptyCart /></div>;
  }
  return (
    <div className="mx-auto max-w-4xl p-4 sm:p-6">
      <PageHeader
        title="Your cart"
        description={cart.restaurant ? `From ${cart.restaurant.name}` : undefined}
        actions={<Button variant="ghost" size="sm" onClick={() => setConfirmClear(true)}><Trash2 className="size-4" aria-hidden />Clear cart</Button>}
      />
      <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
        <Card className="p-5"><CartLines cart={cart} /></Card>
        <Card className="h-fit space-y-5 p-5">
          <CartSummary cart={cart} />
          <Link to="/checkout" className="block"><Button className="w-full" size="lg">Checkout</Button></Link>
        </Card>
      </div>
      <Modal open={confirmClear} onClose={() => setConfirmClear(false)} title="Clear your cart?">
        <p className="text-sm text-stone-600">This removes all {cart.item_count} items from {cart.restaurant?.name}.</p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirmClear(false)}>Keep items</Button>
          <Button variant="danger" onClick={() => { setConfirmClear(false); clear(); }}>Clear cart</Button>
        </div>
      </Modal>
    </div>
  );
}
