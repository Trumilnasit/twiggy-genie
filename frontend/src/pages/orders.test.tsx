import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import { baseUser, mockApi, renderApp, type Handler, type Reply } from "../test-utils";
vi.mock("../api/sse", () => ({ connectEvents: vi.fn(() => () => {}) }));
const now = new Date().toISOString();
const order = (id: string, status: string, restaurant: string) => ({
  order_id: id, status, history: [{ status: "PLACED", at: now }], remaining_eta_minutes: 12, total: 450,
  restaurant: { id: "R1", name: restaurant }, address: "Koregaon Park, Pune", placed_at: now,
  items: [{ dish_id: "D1", name: "Paneer Biryani", price: 225, quantity: 2, veg_type: "veg" }],
});
const past = {
  order_id: "O3", status: "DELIVERED", total: 300, restaurant_name: "Old Place", restaurant: { id: "R5", name: "Old Place" },
  placed_at: now, eta_remaining: null,
  items: [{ dish_id: "D7", name: "Masala Dosa", price: 100, quantity: 1, veg_type: "veg" }, { dish_id: "D8", name: "Peanut Chutney", price: 50, quantity: 2, veg_type: "veg" }],
};
const error = (status: number, code: string, message: string, details = {}): Reply => [status, { error: { code, message, details } }];
function setup(extra: Record<string, Handler> = {}) {
  localStorage.setItem("twiggy_token", "t");
  const calls = mockApi({
    "GET /api/me": [200, baseUser],
    "GET /api/orders/active": [200, { active_orders: [order("O1", "PREPARING", "Spice Hub"), order("O2", "OUT_FOR_DELIVERY", "Dosa Corner")] }],
    "GET /api/orders": [200, { orders: [past] }],
    ...extra,
  });
  renderApp("/orders");
  return calls;
}
afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});
test("the stepper marks the current step and Cancel shows only while cancellation is allowed", async () => {
  setup();
  const preparing = await screen.findByRole("region", { name: "Order from Spice Hub" });
  expect(within(preparing).getByText("Preparing your food")).toBeInTheDocument();
  expect(within(preparing).getByText("Preparing").closest("li")).toHaveAttribute("aria-current", "step");
  expect(within(preparing).getByRole("button", { name: "Cancel order" })).toBeInTheDocument();
  const onTheWay = screen.getByRole("region", { name: "Order from Dosa Corner" });
  expect(within(onTheWay).getByText("Out for delivery").closest("li")).toHaveAttribute("aria-current", "step");
  expect(within(onTheWay).queryByRole("button", { name: "Cancel order" })).toBeNull();
});
test("a rejected cancel shows the server message in the dialog", async () => {
  setup({ "POST /api/orders/O1/cancel": error(409, "CANNOT_CANCEL", "This order is OUT_FOR_DELIVERY and can no longer be cancelled.") });
  fireEvent.click(await screen.findByRole("button", { name: "Cancel order" }));
  fireEvent.click(screen.getByRole("button", { name: "Yes, cancel order" }));
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("can no longer be cancelled"));
});
test("Order again asks before replacing a cart from another restaurant, then offers View cart", async () => {
  let posts = 0;
  const calls = setup({
    "POST /api/cart/items": (body) => {
      posts += 1;
      return posts === 1
        ? error(409, "CART_RESTAURANT_CONFLICT", "Your cart has items from another restaurant.", { current_restaurant: { id: "R9", name: "Pizza Place" }, new_restaurant: { id: "R5", name: "Old Place" }, item_count: 3 })
        : [200, { item_count: body.items[0].quantity }];
    },
  });
  fireEvent.click(await screen.findByRole("tab", { name: "History" }));
  fireEvent.click(await screen.findByRole("button", { name: "Order again" }));
  const dialog = await screen.findByRole("dialog", { name: "Replace your cart?" });
  expect(dialog).toHaveTextContent("Pizza Place");
  fireEvent.click(within(dialog).getByRole("button", { name: "Replace cart" }));
  expect(await screen.findByRole("dialog", { name: "Added to your cart" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "View cart" })).toBeInTheDocument();
  const adds = calls.filter((c) => c.method === "POST" && c.url === "/api/cart/items");
  expect(adds.map((c) => c.body.replace_cart)).toEqual([false, true, false]);
});
test("Order again names the items that could not be added", async () => {
  setup({
    "POST /api/cart/items": (body) => body.items[0].dish_id === "D8"
      ? error(422, "ALLERGEN_CONFLICT", "Contains peanut.", { dish_id: "D8", violation: "peanut" })
      : [200, { item_count: 1 }],
  });
  fireEvent.click(await screen.findByRole("tab", { name: "History" }));
  fireEvent.click(await screen.findByRole("button", { name: "Order again" }));
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("Peanut Chutney: contains peanut");
  expect(screen.getByRole("dialog", { name: "Added to your cart" })).toBeInTheDocument();
});
test("shows a friendly empty state without orders", async () => {
  setup({ "GET /api/orders/active": [200, { active_orders: [] }], "GET /api/orders": [200, { orders: [] }] });
  expect(await screen.findByText("No orders yet")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Ask Genie" })).toBeInTheDocument();
});
