import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Timer } from "lucide-react";
import { api, type Preview } from "../api/client";
import { notifyCartChanged } from "../cart/CartContext";
import { DeliveryAddress } from "../components/cart/DeliveryAddress";
import { OrderSuccess, type PlacedOrder } from "../components/cart/OrderSuccess";
import { WarningChecks } from "../components/cart/WarningChecks";
import { describeCheckoutError } from "../components/cart/checkoutErrors";
import { formatClock, useCountdown } from "../components/cart/useCountdown";
import { Button, Card, PageHeader, ProgressSteps, Skeleton, VegMark, useToast } from "../ui";

const STEPS = ["Review", "Confirm", "Done"];

function Lines({ preview }: { preview: Preview }) {
  return (
    <ul className="divide-y divide-stone-100">
      {preview.lines.map((l) => (
        <li key={l.dish_id} className="flex justify-between gap-3 py-2.5 text-sm">
          <span className="flex items-center gap-2">{l.veg_type && <VegMark type={l.veg_type} />}{l.quantity} × {l.name}</span>
          <span className="font-medium tabular-nums">₹{l.price * l.quantity}</span>
        </li>
      ))}
    </ul>
  );
}

function BackToCart({ message }: { message: string }) {
  return (
    <Card role="alert" className="space-y-3 p-6 text-center">
      <p className="text-sm text-stone-700">{message}</p>
      <Link to="/cart"><Button variant="secondary">Back to cart</Button></Link>
    </Card>
  );
}

export default function Checkout() {
  const toast = useToast();
  const [step, setStep] = useState(0);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [problem, setProblem] = useState("");
  const [ticked, setTicked] = useState<string[]>([]);
  const [placing, setPlacing] = useState(false);
  const [placed, setPlaced] = useState<PlacedOrder | null>(null);
  const latest = useRef(0); // ignore preview responses that were superseded by a newer request

  const loadPreview = useCallback(async (reason?: string) => {
    const ticket = ++latest.current;
    setPreview(null);
    setProblem("");
    setTicked([]);
    try {
      const fresh = await api.post<Preview>("/api/orders/preview");
      if (ticket !== latest.current) return;
      setPreview(fresh);
      if (reason) toast(reason, "info");
    } catch (e) {
      if (ticket === latest.current) setProblem(describeCheckoutError(e).message);
    }
  }, [toast]);

  useEffect(() => { loadPreview(); }, [loadPreview]);

  const secondsLeft = useCountdown(preview?.expires_at, () => {
    setStep(0);
    loadPreview("Your review expired, so we refreshed it. Please check it again.");
  });

  async function place() {
    if (!preview) return;
    setPlacing(true);
    try {
      const order = await api.post<PlacedOrder>("/api/orders", { confirmation_id: preview.confirmation_id, acknowledge_warnings: preview.warnings });
      setPlaced(order);
      setPreview(null); // stops the expiry countdown
      setStep(2);
      notifyCartChanged();
    } catch (e) {
      const { message, refreshPreview } = describeCheckoutError(e);
      if (refreshPreview) { setStep(0); await loadPreview(message); notifyCartChanged(); }
      else setProblem(message);
    } finally {
      setPlacing(false);
    }
  }

  const allTicked = !!preview && preview.warnings.every((w) => ticked.includes(w));
  const toggle = (code: string) => setTicked((t) => (t.includes(code) ? t.filter((c) => c !== code) : [...t, code]));

  return (
    <div className="mx-auto max-w-2xl space-y-5 p-4 sm:p-6">
      <PageHeader title="Checkout" actions={<ProgressSteps steps={STEPS} current={step} />} />
      {step === 2 && placed ? <OrderSuccess order={placed} /> : problem ? <BackToCart message={problem} /> : !preview ? (
        <div aria-busy="true" aria-label="Preparing your order review" className="space-y-3"><Skeleton className="h-8 w-1/2" /><Skeleton className="h-40" /><Skeleton className="h-20" /></div>
      ) : (
        <Card className="space-y-5 p-5 sm:p-6">
          <div>
            <h2 className="text-lg font-semibold">{step === 0 ? "Review your order" : "Confirm and place"}</h2>
            <p className="text-sm text-stone-500">From {preview.restaurant.name} · arrives in about {preview.eta_minutes} min</p>
          </div>
          <Lines preview={preview} />
          <div className="flex justify-between border-t border-stone-200 pt-3 text-base font-semibold"><span>Total</span><span>₹{preview.total}</span></div>
          {step === 0 ? (
            <>
              <DeliveryAddress address={preview.address} />
              <p className="rounded-control bg-stone-100 px-4 py-2.5 text-sm text-stone-700">Pay on delivery. {preview.payment_note}</p>
              <div className="flex justify-between gap-2">
                <Link to="/cart"><Button variant="secondary">Back to cart</Button></Link>
                <Button onClick={() => setStep(1)}>Continue</Button>
              </div>
            </>
          ) : (
            <>
              <WarningChecks preview={preview} ticked={ticked} onToggle={toggle} />
              <p className="flex items-center gap-1.5 text-xs text-stone-500"><Timer className="size-3.5" aria-hidden />This review is valid for {formatClock(secondsLeft)}</p>
              <div className="flex justify-between gap-2">
                <Button variant="secondary" onClick={() => setStep(0)}>Back</Button>
                <Button onClick={place} disabled={!allTicked} loading={placing}>Place order</Button>
              </div>
            </>
          )}
        </Card>
      )}
    </div>
  );
}
