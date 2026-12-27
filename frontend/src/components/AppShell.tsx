import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { ChevronDown, LogOut, MessageCircle, ShoppingBag, Store, Receipt, UserRound, X, type LucideIcon } from "lucide-react";
import { api, type HealthInfo } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { CartProvider, useCart } from "../cart/CartContext";
import { CartDrawer } from "./cart/CartDrawer";
import { Avatar, Logo, VegMark, cn, dietMark } from "../ui";

const NAV: { to: string; label: string; title: string; icon: LucideIcon; mobile: boolean }[] = [
  { to: "/chat", label: "Genie", title: "Chat with Genie", icon: MessageCircle, mobile: true },
  { to: "/browse", label: "Browse", title: "Browse restaurants", icon: Store, mobile: true },
  { to: "/orders", label: "Orders", title: "Your orders", icon: Receipt, mobile: true },
  { to: "/profile", label: "Profile", title: "Your profile", icon: UserRound, mobile: true },
];

const titleFor = (path: string) => NAV.find((n) => path.startsWith(n.to))?.title ?? (path.startsWith("/connect") ? "Connect your AI assistant" : path.startsWith("/cart") ? "Your cart" : path.startsWith("/checkout") ? "Checkout" : path.startsWith("/restaurants") ? "Restaurant" : "Twiggy");

function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col border-r border-stone-200 bg-white p-4 lg:flex">
      <Logo className="px-2 py-3" />
      <nav aria-label="Main" className="mt-6 space-y-1">
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} className={({ isActive }) => cn("flex items-center gap-3 rounded-control px-3 py-2.5 text-sm font-medium transition", isActive ? "bg-brand-50 text-brand-700" : "text-stone-600 hover:bg-stone-100")}>
            <Icon className="size-5" aria-hidden />{label}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}

function BottomTabs() {
  return (
    <nav aria-label="Sections" className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-4 border-t border-stone-200 bg-white pb-[env(safe-area-inset-bottom)] lg:hidden">
      {NAV.filter((n) => n.mobile).map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} className={({ isActive }) => cn("flex flex-col items-center gap-0.5 py-2 text-xs font-medium", isActive ? "text-brand-700" : "text-stone-500")}>
          <Icon className="size-5" aria-hidden />{label}
        </NavLink>
      ))}
    </nav>
  );
}

function CartButton() {
  const { count, openDrawer } = useCart();
  return (
    <button onClick={openDrawer} aria-label={`Cart, ${count} ${count === 1 ? "item" : "items"}`} className="relative grid size-10 place-items-center rounded-full text-stone-700 hover:bg-stone-100">
      <ShoppingBag className="size-5" aria-hidden />
      {count > 0 && <span className="absolute -right-0.5 -top-0.5 grid min-w-5 place-items-center rounded-full bg-brand-600 px-1 text-[11px] font-semibold text-white">{count}</span>}
    </button>
  );
}

function ProfileSummary() {
  const { user } = useAuth();
  if (!user) return null;
  const n = user.allergens.length;
  return (
    <div aria-label="Profile summary" className="hidden items-center gap-2 rounded-full bg-stone-100 px-3 py-1.5 text-xs font-medium text-stone-700 md:flex">
      <VegMark type={dietMark(user.diet)} />
      <span title={user.allergens.join(", ")}>{n === 0 ? "No allergens" : `${n} ${n === 1 ? "allergen" : "allergens"}`}</span>
      <span aria-hidden className="text-stone-300">|</span>
      <span>{user.city}</span>
    </div>
  );
}

function AccountMenu() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [open]);

  const label = user?.name || user?.email || "Account";
  return (
    <div ref={ref} className="relative">
      <button onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open} aria-label="Account menu" className="flex items-center gap-1 rounded-full p-0.5 hover:bg-stone-100">
        <Avatar name={label} size="sm" /><ChevronDown className="hidden size-4 text-stone-500 sm:block" aria-hidden />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-12 z-40 w-56 animate-rise rounded-card border border-stone-200 bg-white p-1.5 shadow-soft">
          <div className="border-b border-stone-100 px-3 py-2"><p className="truncate text-sm font-semibold">{user?.name || "Guest"}</p><p className="truncate text-xs text-stone-500">{user?.email}</p></div>
          <button role="menuitem" onClick={() => { setOpen(false); navigate("/profile"); }} className="mt-1 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-stone-100"><UserRound className="size-4" />Profile</button>
          <button role="menuitem" onClick={signOut} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-red-700 hover:bg-red-50"><LogOut className="size-4" />Sign out</button>
        </div>
      )}
    </div>
  );
}

function DemoBanner() {
  const [demo, setDemo] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  useEffect(() => {
    api.get<HealthInfo>("/health").then((h) => setDemo(h.simulator_mode === "demo")).catch(() => {});
  }, []);
  if (!demo || dismissed) return null;
  return (
    <div role="status" className="flex items-center justify-center gap-3 bg-amber-100 px-4 py-1.5 text-sm text-amber-900">
      <span>Demo: orders are simulated and complete in about 3 minutes.</span>
      <button onClick={() => setDismissed(true)} aria-label="Dismiss notice" className="rounded p-0.5 hover:bg-amber-200"><X className="size-4" /></button>
    </div>
  );
}

function Shell() {
  const { pathname } = useLocation();
  const { refresh } = useCart();
  useEffect(() => { refresh(); }, [pathname, refresh]);
  return (
    <div className="min-h-screen lg:pl-64">
      <Sidebar />
      <DemoBanner />
      <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-stone-200 bg-white/90 px-4 backdrop-blur sm:px-6">
        <Logo className="lg:hidden" />
        <h2 className="hidden text-lg font-semibold tracking-tight lg:block">{titleFor(pathname)}</h2>
        <div className="ml-auto flex items-center gap-2 sm:gap-3">
          <ProfileSummary />
          <CartButton />
          <AccountMenu />
        </div>
      </header>
      <div className="min-w-0 pb-20 lg:pb-0"><Outlet /></div>
      <BottomTabs />
      <CartDrawer />
    </div>
  );
}

export default function AppShell() {
  return <CartProvider><Shell /></CartProvider>;
}
