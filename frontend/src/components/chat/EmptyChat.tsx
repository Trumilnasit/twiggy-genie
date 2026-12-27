import { Flame, IceCreamCone, Leaf, Users, ShieldCheck, Sparkles, Sprout, Timer, History, type LucideIcon } from "lucide-react";
import { useAuth } from "../../auth/AuthContext";
import { Badge, VegMark, dietMark } from "../../ui";
import type { DaySuggestions } from "../../api/chatTypes";
import type { UsualSuggestion } from "../../api/client";
const STARTERS: { icon: LucideIcon; title: string; hint: string; prompt: string }[] = [
  { icon: Leaf, title: "Veg dinner under ₹300", hint: "A filling meal that stays on budget", prompt: "Veg dinner under ₹300" },
  { icon: Flame, title: "Something spicy", hint: "Ready in 30 minutes", prompt: "Something spicy, ready in 30 min" },
  { icon: Sprout, title: "A light Jain lunch", hint: "Jain-friendly dishes only", prompt: "A light Jain lunch" },
  { icon: IceCreamCone, title: "Dessert under ₹150", hint: "Something sweet to finish", prompt: "Dessert under ₹150" },
  { icon: Users, title: "Order with friends", hint: "Share a link, everyone adds their own food", prompt: "Order with friends" },
  { icon: Timer, title: "Quick bite in 20 min", hint: "Fastest options near you", prompt: "Something quick, ready in 20 minutes" },
];
const DIET_LABEL = { veg: "Vegetarian", jain: "Jain", eggetarian: "Eggetarian", nonveg: "Non-vegetarian" };
const pretty = (a: string) => a.replaceAll("_", " ");
interface Props {
  usual: UsualSuggestion | null;
  day: DaySuggestions | null;
  onPick: (text: string) => void;
}
export default function EmptyChat({ usual, day, onPick }: Props) {
  const { user } = useAuth();
  const first = user?.name?.trim().split(/\s+/)[0] || "there";
  const allergens = user?.allergens ?? [];
  return (
    <div className="mx-auto flex max-w-xl flex-col items-center gap-5 py-6 text-center">
      <span className="grid size-14 place-items-center rounded-2xl bg-gradient-to-br from-brand-500 to-accent-500 text-white shadow-soft"><Sparkles className="size-7" aria-hidden /></span>
      <div>
        <h2 className="text-2xl font-bold tracking-tight">Hi {first}, what are you craving?</h2>
        <p className="mt-1 text-sm text-stone-500">Just tell Genie what you feel like. It finds the food and checks with you before ordering.</p>
      </div>
      {day?.headline && <p className="-mb-2 text-base font-medium text-brand-700">{day.headline}</p>}
      {user && (
        <div className="space-y-2">
          <div className="flex flex-wrap justify-center gap-2" aria-label="Your profile">
            <Badge><VegMark type={dietMark(user.diet)} />{DIET_LABEL[user.diet]}</Badge>
            {allergens.map((a) => <Badge key={a} tone="warning">No {pretty(a)}</Badge>)}
            <Badge>{user.city}</Badge>
          </div>
          <p className="flex items-center justify-center gap-1.5 text-sm text-green-800">
            <ShieldCheck className="size-4 shrink-0" aria-hidden />
            {allergens.length
              ? `We'll never add dishes with ${allergens.map(pretty).join(", ")}.`
              : "We'll check every dish against your diet."}
          </p>
        </div>
      )}
      <div className="grid w-full gap-3 sm:grid-cols-2">
        {usual && (
          <button type="button" onClick={() => onPick("Order my usual")} className="flex items-start gap-3 rounded-card border border-brand-300 bg-brand-50 p-4 text-left transition hover:shadow-soft sm:col-span-2">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-100 text-brand-700"><History className="size-5" aria-hidden /></span>
            <span><span className="block font-semibold">Your usual</span><span className="block text-sm text-stone-600">{usual.message.replace(/\?$/, "")}</span></span>
          </button>
        )}
        {day?.prompts.map((prompt) => (
          <button key={prompt} type="button" onClick={() => onPick(prompt)} className="flex min-h-11 items-start gap-3 rounded-card border border-brand-200 bg-white p-4 text-left transition hover:border-brand-300 hover:shadow-soft">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-700"><Sparkles className="size-5" aria-hidden /></span>
            <span><span className="block font-semibold">{prompt}</span><span className="block text-sm text-stone-500">Picked for right now</span></span>
          </button>
        ))}
        {STARTERS.map(({ icon: Icon, title, hint, prompt }) => (
          <button key={title} type="button" onClick={() => onPick(prompt)} className="flex items-start gap-3 rounded-card border border-stone-200 bg-white p-4 text-left transition hover:border-stone-300 hover:shadow-soft">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-stone-100 text-stone-600"><Icon className="size-5" aria-hidden /></span>
            <span><span className="block font-semibold">{title}</span><span className="block text-sm text-stone-500">{hint}</span></span>
          </button>
        ))}
      </div>
      <p className="text-xs text-stone-500">Tip: type "share my cart with friends" or "group order" to invite friends.</p>
    </div>
  );
}
