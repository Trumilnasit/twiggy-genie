import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach } from "vitest";
import { apiError, baseUser, mockApi, renderApp } from "../test-utils";

const line = (id: string, name: string, price: number, quantity: number) => ({ dish_id: id, name, price, quantity, line_total: price * quantity });
const cartOf = (lines: ReturnType<typeof line>[], budget: number | null = 500) => {
  const total = lines.reduce((s, l) => s + l.line_total, 0);
  return { restaurant: { id: "R1", name: "Spice Hub" }, lines, total, budget, warnings_preview: [], eta_minutes: 32, version: 1, item_count: lines.reduce((s, l) => s + l.quantity, 0) };
};
const previewOf = (id: string, warnings: string[] = [], total = 450) => ({
  confirmation_id: id, expires_at: new Date(Date.now() + 600_000).toISOString(), restaurant: { id: "R1", name: "Spice Hub" },
  lines: [{ dish_id: "D1", name: "Paneer Biryani", price: 225, quantity: 2 }], total, eta_minutes: 32, address: "12 Lane 5, Koregaon Park, Pune",
  warnings, over_budget_by: warnings.includes("OVER_BUDGET") ? 50 : 0, payment_note: "Payment is due on delivery.", summary: "",
});
const base = (cart: unknown) => ({ "GET /api/me": [200, baseUser] as [number, unknown], "GET /api/cart": [200, cart] as [number, unknown] });

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});
beforeEach(() => localStorage.setItem("twiggy_token", "t"));

test("drawer lists lines and the stepper sends set_quantity", async () => {
  const cart = cartOf([line("D1", "Paneer Biryani", 225, 2)]);
  const calls = mockApi({ ...base(cart), "POST /api/cart/items": [200, cartOf([line("D1", "Paneer Biryani", 225, 3)])] });
  renderApp("/cart");
  fireEvent.click(await screen.findByRole("button", { name: "Cart, 2 items" }));
  const drawer = await screen.findByRole("dialog", { name: "Your cart" });
  expect(within(drawer).getByText("Paneer Biryani")).toBeInTheDocument();
  expect(within(drawer).getByText(/Deliver to Asha Rao/)).toBeInTheDocument();
  fireEvent.click(within(drawer).getByRole("button", { name: "Increase quantity of Paneer Biryani" }));
  await waitFor(() => expect(calls.find((c) => c.url === "/api/cart/items")?.body).toEqual({ dish_id: "D1", quantity: 3, mode: "set_quantity" }));
  expect(await within(drawer).findByText("₹175 over your ₹500 budget")).toBeInTheDocument();
});

test("budget meter turns to over-budget state", async () => {
  mockApi(base(cartOf([line("D1", "Paneer Biryani", 300, 2)])));
  renderApp("/cart");
  expect(await screen.findByText("₹100 over your ₹500 budget")).toBeInTheDocument();
  expect(screen.getByRole("progressbar", { name: "Budget used" })).toHaveAttribute("data-state", "over");
});

test("empty cart shows a friendly state with ways forward", async () => {
  mockApi(base(cartOf([])));
  renderApp("/cart");
  expect(await screen.findByText("Your cart is empty")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Browse restaurants" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Ask Genie" })).toBeInTheDocument();
});

test("checkout needs every warning ticked and sends them as acknowledge_warnings", async () => {
  const calls = mockApi({
    ...base(cartOf([line("D1", "Paneer Biryani", 225, 2)])),
    "POST /api/orders/preview": [200, previewOf("conf_1", ["OVER_BUDGET", "HIGH_VALUE"], 2500)],
    "POST /api/orders": [200, { order_id: "ord_abc123", status: "PLACED", eta_minutes: 32, total: 2500, restaurant: { id: "R1", name: "Spice Hub" } }],
  });
  renderApp("/checkout");
  fireEvent.click(await screen.findByRole("button", { name: "Continue" }));
  const place = screen.getByRole("button", { name: "Place order" });
  expect(place).toBeDisabled();
  fireEvent.click(screen.getByLabelText("I know this is ₹50 over my budget"));
  expect(place).toBeDisabled();
  fireEvent.click(screen.getByLabelText(/high-value order above ₹2,000/));
  expect(place).toBeEnabled();
  fireEvent.click(place);
  expect(await screen.findByText("Order placed!")).toBeInTheDocument();
  expect(calls.find((c) => c.method === "POST" && c.url === "/api/orders")?.body).toEqual({ confirmation_id: "conf_1", acknowledge_warnings: ["OVER_BUDGET", "HIGH_VALUE"] });
  expect(screen.getByRole("button", { name: "Track order" })).toBeInTheDocument();
});

test("an expired confirmation triggers a fresh preview", async () => {
  let previews = 0;
  const calls = mockApi({
    ...base(cartOf([line("D1", "Paneer Biryani", 225, 2)])),
    "POST /api/orders/preview": () => [200, previewOf(`conf_${++previews}`)],
    "POST /api/orders": apiError(409, "CONFIRMATION_EXPIRED", "Expired"),
  });
  renderApp("/checkout");
  fireEvent.click(await screen.findByRole("button", { name: "Continue" }));
  fireEvent.click(screen.getByRole("button", { name: "Place order" }));
  expect(await screen.findByText(/timed out, so we refreshed it/)).toBeInTheDocument();
  await waitFor(() => expect(calls.filter((c) => c.url === "/api/orders/preview")).toHaveLength(2));
  expect(await screen.findByRole("button", { name: "Continue" })).toBeInTheDocument();
});
