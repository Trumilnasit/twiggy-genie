import type { ReactNode } from "react";
import { MessageCircle, ShieldCheck, Truck } from "lucide-react";
import { Logo } from "../ui";

const POINTS = [
  { icon: ShieldCheck, title: "Allergy-safe ordering", text: "Dishes with your allergens never reach your cart." },
  { icon: MessageCircle, title: "Order by chatting with Genie", text: "Just tell Genie what you feel like. It finds it and checks with you before ordering." },
  { icon: Truck, title: "Live order tracking", text: "Live tracking from kitchen to doorstep." },
];

function Illustration() {
  return (
    <div className="relative mx-auto mt-10 h-52 w-72" aria-hidden>
      <div className="absolute -left-4 top-4 size-24 rounded-full bg-white/10" />
      <div className="absolute -right-2 bottom-0 size-32 rounded-full bg-white/10" />
      <svg viewBox="0 0 200 140" className="absolute inset-0 size-full">
        <path d="M70 30c-6 10 6 14 0 24M100 24c-6 10 6 14 0 24M130 30c-6 10 6 14 0 24" stroke="white" strokeOpacity=".6" strokeWidth="4" strokeLinecap="round" fill="none" />
        <path d="M30 70h140a70 60 0 0 1-140 0z" fill="white" />
        <ellipse cx="100" cy="70" rx="70" ry="10" fill="#fed7aa" />
        <circle cx="75" cy="68" r="8" fill="#f97316" /><circle cx="105" cy="66" r="9" fill="#16a34a" /><circle cx="130" cy="69" r="7" fill="#f43f5e" />
        <rect x="70" y="128" width="60" height="6" rx="3" fill="white" fillOpacity=".5" />
      </svg>
      <div className="absolute -right-6 top-2 flex items-center gap-1.5 rounded-full bg-white px-3 py-1.5 text-xs font-semibold text-green-700 shadow-soft">
        <ShieldCheck className="size-4" /> Safe for you
      </div>
    </div>
  );
}

/** Split auth layout: brand panel on the left (large screens), form on the right. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.05fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-gradient-to-br from-brand-600 via-brand-500 to-accent-500 p-12 text-white lg:flex lg:flex-col">
        <Logo light />
        <h2 className="mt-16 max-w-md text-4xl font-bold leading-tight">Order what you love, safely.</h2>
        <ul className="mt-8 max-w-md space-y-5">
          {POINTS.map(({ icon: Icon, title, text }) => (
            <li key={title} className="flex gap-4">
              <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-white/20"><Icon className="size-5" aria-hidden /></span>
              <div><p className="font-semibold">{title}</p><p className="text-sm text-white/85">{text}</p></div>
            </li>
          ))}
        </ul>
        <Illustration />
      </aside>
      <main className="flex items-start justify-center px-4 py-8 sm:px-8 lg:items-center">
        <div className="w-full max-w-md space-y-6">
          <Logo className="lg:hidden" />
          {children}
        </div>
      </main>
    </div>
  );
}
