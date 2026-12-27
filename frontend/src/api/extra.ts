import { notifyCartChanged } from "../cart/CartContext";
import { api, type Dish, type Cart, type SearchResult } from "./client";

export const CUISINES = [
  "South Indian", "Chinese", "Street Food", "Healthy", "North Indian", "Seafood", "Biryani", "Desserts",
];
export const ALLERGENS = ["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"];
export const DIETS = ["veg", "eggetarian", "nonveg", "jain"] as const;

export const DIET_LABELS: Record<string, string> = { veg: "Vegetarian", eggetarian: "Eggetarian", jain: "Jain", nonveg: "Non-vegetarian" };
export const allergenLabel = (a: string) => a.replace("_", " ");
export interface MenuDish extends Dish {
  prep_minutes: number;
  safe: boolean;
  reasons: string[];
}
export interface Menu {
  restaurant: { id: string; name: string; cuisine: string; rating: number; is_open: boolean; distance_km: number; deliverable: boolean; description: string };
  dishes: MenuDish[];
  profile_applied: ProfileApplied;
}
export interface ProfileApplied {
  diet: string;
  allergens: string[];
  budget: number | null;
  address: string;
}
export interface BrowseResult extends SearchResult {
  profile_applied: ProfileApplied;
}
export interface RestaurantRef {
  id: string;
  name: string;
}
export interface ConflictDetails {
  current_restaurant: RestaurantRef;
  new_restaurant: RestaurantRef;
  item_count: number;
}
export interface Neighbourhood {
  name: string;
  lat: number;
  lng: number;
  is_central: boolean;
}
export interface PersonalToken {
  id: string;
  created_at: string | null;
  expires_at: string;
  revoked: boolean;
}
export interface CreatedToken {
  id: string;
  token: string;
  expires_at: string;
}

export const addDish = async (dishId: string, replaceCart = false) => {
  const cart = await api.post<Cart>("/api/cart/items", { dish_id: dishId, quantity: 1, replace_cart: replaceCart });
  notifyCartChanged();
  return cart;
};

export const MAX_DISH_QUANTITY = 20;
export const setDishQuantity = async (dishId: string, quantity: number) => {
  const cart = await api.post<Cart>("/api/cart/items", { dish_id: dishId, quantity, mode: "set_quantity" });
  notifyCartChanged();
  return cart;
};
