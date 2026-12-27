import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import ReplaceCartDialog from "../ReplaceCartDialog";
import DishRow from "./DishRow";
import { addDish } from "../../api/extra";
import { apiError, baseUser, mockApi, renderApp } from "../../test-utils";

const dish = {
  id: "D1", name: "Satay", price: 200, veg_type: "nonveg" as const, jain_friendly: false, spice_level: 2,
  allergens: ["peanut"], eta_minutes: 25, rating: 4, safe: false, reasons: ["Contains peanut, which you avoid."],
};
const safeDish = { ...dish, id: "D2", name: "Paneer Tikka", veg_type: "veg" as const, allergens: [], safe: true, reasons: [] };
const profile = { diet: "veg", allergens: ["peanut"], budget: 400, address: "Pune" };
const menu = {
  restaurant: { id: "R1", name: "Spice Hub", cuisine: "North Indian", rating: 4.4, is_open: true, distance_km: 2.1, deliverable: true, description: "North Indian kitchen in Pune." },
  dishes: [safeDish, dish],
  profile_applied: profile,
};
const conflict = { current_restaurant: { id: "R9", name: "Old Place" }, new_restaurant: { id: "R1", name: "Spice Hub" }, item_count: 3 };
const search = {
  restaurants: [{ id: "R1", name: "Spice Hub", cuisine: "North Indian", rating: 4.4, is_open: true, distance_km: 2.1, description: "", dishes: [safeDish] }],
  hidden_unsafe_count: 2,
  profile_applied: profile,
};

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

function signedIn(routes: Parameters<typeof mockApi>[0]) {
  localStorage.setItem("twiggy_token", "t");
  return mockApi({ "GET /api/me": [200, baseUser], "GET /health": [200, { status: "ok" }], ...routes });
}

test("replace dialog explains the swap and offers Replace cart / Keep my cart", () => {
  const yes = vi.fn();
  const no = vi.fn();
  const conflict = { current_restaurant: { id: "R1", name: "Old Place" }, new_restaurant: { id: "R2", name: "New Place" }, item_count: 3 };
  render(<ReplaceCartDialog conflict={conflict} onYes={yes} onNo={no} />);
  expect(screen.getByRole("heading")).toHaveTextContent("Start a new cart?");
  expect(screen.getByText(/Your cart has 3 items from Old Place\. Adding from New Place will replace them\./)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Replace cart" }));
  fireEvent.click(screen.getByRole("button", { name: "Keep my cart" }));
  expect(yes).toHaveBeenCalledOnce();
  expect(no).toHaveBeenCalledOnce();
});

test("unsafe dish shows why it is not suitable, disables Add and never calls the API", () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  const onAdd = vi.fn();
  render(<ul><DishRow dish={dish} onAdd={onAdd} /></ul>);
  expect(screen.getByText(/Not suitable: Contains peanut, which you avoid\./)).toBeInTheDocument();
  const button = screen.getByRole("button", { name: "Add Satay" });
  expect(button).toBeDisabled();
  fireEvent.click(button);
  expect(onAdd).not.toHaveBeenCalled();
  expect(fetchMock).not.toHaveBeenCalled();
});

test("addDish re-sends with replace_cart true", async () => {
  const fetchMock = vi.fn(async () => new Response("{}", { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
  await addDish("D1", true);
  const call = fetchMock.mock.calls[0] as unknown as [string, { body: string }];
  expect(JSON.parse(call[1].body)).toMatchObject({ dish_id: "D1", replace_cart: true });
});

test("menu stepper sends set_quantity (0 removes) and the mini cart bar links to the cart", async () => {
  let quantity = 1;
  const calls = signedIn({
    "GET /api/restaurants/R1/menu": [200, menu],
    "GET /api/cart": () => [200, {
      restaurant: { id: "R1", name: "Spice Hub" }, total: quantity * 200, item_count: quantity,
      lines: quantity ? [{ dish_id: "D2", name: "Paneer Tikka", price: 200, quantity, line_total: quantity * 200 }] : [],
    }],
    "POST /api/cart/items": (body) => { quantity = body.quantity; return [200, {}]; },
  });
  renderApp("/restaurants/R1");
  const bar = await screen.findByRole("link", { name: /1 item · ₹200\s*View cart/ });
  expect(bar).toHaveAttribute("href", "/cart");
  fireEvent.click(await screen.findByRole("button", { name: "Add one more Paneer Tikka" }));
  await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ dish_id: "D2", quantity: 2, mode: "set_quantity" }));
  expect(await screen.findByRole("link", { name: /2 items · ₹400\s*View cart/ })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Remove one Paneer Tikka" }));
  await screen.findByRole("link", { name: /1 item · ₹200\s*View cart/ });
  fireEvent.click(screen.getByRole("button", { name: "Remove one Paneer Tikka" }));
  await waitFor(() => expect(calls.filter((c) => c.method === "POST").at(-1)?.body.quantity).toBe(0));
  await waitFor(() => expect(screen.queryByRole("link", { name: /View cart/ })).toBeNull());
  expect(screen.getByText(/Not suitable: Contains peanut/)).toBeInTheDocument();
});

test("browse shows the safety banner, hidden count, and a restaurant conflict can be replaced", async () => {
  const calls = signedIn({
    "GET /api/restaurants": [200, search],
    "POST /api/cart/items": (body) => body.replace_cart ? [200, {}] : [409, { error: { code: "CART_RESTAURANT_CONFLICT", message: "Cart has another restaurant.", details: conflict } }],
  });
  renderApp("/browse?veg_only=true");
  expect(await screen.findByText(/fit your vegetarian diet and avoid peanut/)).toBeInTheDocument();
  expect(screen.getByText(/2 dishes hidden/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Remove filter Veg only" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Add Paneer Tikka" }));
  expect(await screen.findByText(/Adding from Spice Hub will replace them/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Replace cart" }));
  await waitFor(() => expect(calls.filter((c) => c.method === "POST").at(-1)?.body).toMatchObject({ dish_id: "D2", replace_cart: true }));
});

test("browse shows an error state with Retry", async () => {
  signedIn({ "GET /api/restaurants": apiError(500, "SERVER_ERROR", "Server is down") });
  renderApp("/browse");
  expect(await screen.findByText("We couldn't load restaurants")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
});
