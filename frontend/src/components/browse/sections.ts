import type { MenuDish } from "../../api/extra";

export interface MenuSection {
  id: string;
  title: string;
  dishes: MenuDish[];
}

const RECOMMENDED_COUNT = 5;

/** Top-rated safe dishes first, then the rest grouped by food type. A dish appears in one section only. */
export function menuSections(dishes: MenuDish[]): MenuSection[] {
  const byRating = [...dishes].sort((a, b) => b.rating - a.rating || a.price - b.price || a.id.localeCompare(b.id));
  const recommended = byRating.filter((d) => d.safe).slice(0, RECOMMENDED_COUNT);
  const taken = new Set(recommended.map((d) => d.id));
  const rest = byRating.filter((d) => !taken.has(d.id));
  const sections: MenuSection[] = [
    { id: "recommended", title: "Recommended", dishes: recommended },
    { id: "veg", title: "Vegetarian", dishes: rest.filter((d) => d.veg_type === "veg") },
    { id: "egg", title: "Eggs", dishes: rest.filter((d) => d.veg_type === "egg") },
    { id: "nonveg", title: "Non-vegetarian", dishes: rest.filter((d) => d.veg_type === "nonveg") },
  ];
  return sections.filter((s) => s.dishes.length > 0);
}
