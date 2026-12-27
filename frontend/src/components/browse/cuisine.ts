import { ChefHat, Cake, CookingPot, Fish, Flame, Leaf, Salad, Soup, Utensils, type LucideIcon } from "lucide-react";
import type { Dish } from "../../api/client";

export interface CuisineTheme {
  icon: LucideIcon;
  cover: string;
}

// Full class names so Tailwind can see them. No photos: a gradient and an icon per cuisine.
const THEMES: Record<string, CuisineTheme> = {
  "South Indian": { icon: Soup, cover: "from-emerald-400 to-teal-600" },
  "North Indian": { icon: Flame, cover: "from-orange-400 to-red-600" },
  Chinese: { icon: Utensils, cover: "from-rose-400 to-red-700" },
  "Street Food": { icon: ChefHat, cover: "from-amber-400 to-orange-600" },
  Healthy: { icon: Salad, cover: "from-lime-400 to-green-600" },
  Seafood: { icon: Fish, cover: "from-sky-400 to-blue-700" },
  Biryani: { icon: CookingPot, cover: "from-yellow-400 to-amber-700" },
  Desserts: { icon: Cake, cover: "from-pink-400 to-fuchsia-600" },
};
const FALLBACK: CuisineTheme = { icon: Leaf, cover: "from-stone-400 to-stone-600" };

export const themeFor = (cuisine: string): CuisineTheme => THEMES[cuisine] ?? FALLBACK;

/** ₹ to ₹₹₹₹ from the average price of the dishes we know about. */
export function priceBand(dishes: Pick<Dish, "price">[]): number {
  if (dishes.length === 0) return 1;
  const avg = dishes.reduce((sum, d) => sum + d.price, 0) / dishes.length;
  return avg < 150 ? 1 : avg < 250 ? 2 : avg < 400 ? 3 : 4;
}

export const fastestEta = (dishes: Pick<Dish, "eta_minutes">[]): number | null =>
  dishes.length ? Math.min(...dishes.map((d) => d.eta_minutes)) : null;

/** "Known for Rasmalai, Gulab Jamun" from the server description, or "" when it has none. */
export const knownFor = (description: string): string => description.match(/Known for .+$/)?.[0] ?? "";
