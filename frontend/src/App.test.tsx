import { fireEvent, screen } from "@testing-library/react";
import { afterEach } from "vitest";
import { apiError, baseUser, mockApi, renderApp } from "./test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

test("logged-out visitors are sent to the login page with sample accounts", () => {
  renderApp("/");
  expect(screen.getByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Explore with a sample account" })).toBeInTheDocument();
  expect(screen.getAllByRole("button", { name: /,.*,/ })).toHaveLength(6);
});

test("shell shows the profile summary, cart badge and a dismissible demo banner", async () => {
  localStorage.setItem("twiggy_token", "t");
  mockApi({
    "GET /api/me": [200, baseUser],
    "GET /health": [200, { status: "ok", simulator_mode: "demo" }],
    "GET /api/cart": [200, { lines: [], item_count: 3, total: 0 }],
  });
  renderApp("/");
  expect(await screen.findByText("1 allergen")).toBeInTheDocument();
  expect(screen.getByText("Pune")).toBeInTheDocument();
  expect(await screen.findByRole("button", { name: "Cart, 3 items" })).toBeInTheDocument();
  expect(await screen.findByRole("status")).toHaveTextContent("about 3 minutes");
  expect(await screen.findByRole("textbox", { name: "Message" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Dismiss notice" }));
  expect(screen.queryByText(/about 3 minutes/)).toBeNull();
});

test("no banner outside demo mode", async () => {
  localStorage.setItem("twiggy_token", "t");
  mockApi({ "GET /api/me": [200, baseUser], "GET /health": [200, { simulator_mode: "realistic" }] });
  renderApp("/");
  await screen.findByText("1 allergen");
  expect(screen.queryByRole("status")).toBeNull();
});

test("sign out from the account menu returns to login", async () => {
  localStorage.setItem("twiggy_token", "t");
  mockApi({ "GET /api/me": [200, baseUser], "GET /health": [200, {}], "GET /api/neighbourhoods": [200, { neighbourhoods: [] }] });
  renderApp("/profile");
  fireEvent.click(await screen.findByRole("button", { name: "Account menu" }));
  fireEvent.click(await screen.findByRole("menuitem", { name: "Sign out" }));
  expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
  expect(localStorage.getItem("twiggy_token")).toBeNull();
});

test("users who have not onboarded are redirected to the welcome wizard", async () => {
  localStorage.setItem("twiggy_token", "t");
  mockApi({ "GET /api/me": [200, { ...baseUser, onboarded: false }] });
  renderApp("/orders");
  expect(await screen.findByRole("heading", { name: "Welcome, Asha" })).toBeInTheDocument();
});

test("an expired session logs out and explains why", async () => {
  localStorage.setItem("twiggy_token", "t");
  mockApi({ "GET /api/me": apiError(401, "UNAUTHORIZED", "Invalid token.") });
  renderApp("/chat");
  expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
  expect(await screen.findByText("Session expired, please sign in again.")).toBeInTheDocument();
  expect(localStorage.getItem("twiggy_token")).toBeNull();
});
