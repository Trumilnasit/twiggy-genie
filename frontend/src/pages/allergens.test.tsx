import { screen, waitFor } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import { baseUser, mockApi, renderApp } from "../test-utils";
vi.mock("../api/sse", () => ({ connectEvents: vi.fn(() => () => {}) }));
afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});
test("profile hides unselected allergens that never occur for the diet, but keeps selected ones", async () => {
  localStorage.setItem("twiggy_token", "t");
  mockApi({
    "GET /api/me": [200, { ...baseUser, diet: "veg", allergens: ["shellfish"] }],
    "GET /api/neighbourhoods": [200, { neighbourhoods: [{ name: "Koregaon Park", lat: 0, lng: 0, is_central: true }] }],
    "GET /api/allergens": [200, { diet: "veg", allergens: ["dairy", "gluten"] }],
  });
  renderApp("/profile");
  expect(await screen.findByText("Showing allergens found in vegetarian dishes.")).toBeInTheDocument();
  const group = screen.getByRole("group", { name: "Allergies" });
  expect(group).toHaveTextContent("dairy");
  expect(group).toHaveTextContent("shellfish");
  await waitFor(() => expect(group).not.toHaveTextContent("soy"));
  expect(group).not.toHaveTextContent("peanut");
});
