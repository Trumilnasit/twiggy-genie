import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach } from "vitest";
import { baseUser, mockApi, renderApp } from "../test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

const next = () => fireEvent.click(screen.getByRole("button", { name: /Continue|Finish/ }));

function setup() {
  localStorage.setItem("twiggy_token", "t");
  let me = { ...baseUser, onboarded: false };
  const calls = mockApi({
    "GET /api/me": () => [200, me],
    "GET /api/neighbourhoods": [200, { neighbourhoods: [{ name: "Koregaon Park", lat: 0, lng: 0, is_central: true }, { name: "Baner", lat: 0, lng: 0, is_central: false }] }],
    "PUT /api/profile": () => { me = { ...me, onboarded: true }; return [200, me]; },
    "GET /health": [200, {}],
  });
  renderApp("/welcome");
  return calls;
}

test("each step blocks Continue until it is valid", async () => {
  setup();
  await screen.findByRole("heading", { name: "Welcome, Asha" });
  fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "" } });
  next();
  expect(screen.getByRole("alert")).toHaveTextContent("Please enter your name.");
  fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Asha Rao" } });
  next();
  next();
  expect(screen.getByRole("alert")).toHaveTextContent("Choose how you eat");
  fireEvent.click(screen.getByText(/Plant-based dishes/));
  next();
  next();
  expect(screen.getByRole("alert")).toHaveTextContent("No allergies");
  fireEvent.click(screen.getByRole("button", { name: "No allergies" }));
  next();
  next();
  expect(screen.getByRole("alert")).toHaveTextContent("Choose your city.");
});

test("completing every step saves one profile payload and lands on chat", async () => {
  const calls = setup();
  await screen.findByRole("heading", { name: "Welcome, Asha" });
  next();
  fireEvent.click(screen.getByRole("button", { name: /Jain/ }));
  next();
  fireEvent.click(screen.getByRole("button", { name: "dairy" }));
  fireEvent.click(screen.getByRole("button", { name: "peanut" }));
  next();
  fireEvent.click(screen.getByRole("button", { name: "Pune" }));
  fireEvent.click(await screen.findByRole("button", { name: "Baner" }));
  fireEvent.change(screen.getByLabelText("Address"), { target: { value: "Flat 4B, MG Road" } });
  next();
  fireEvent.click(screen.getByRole("button", { name: "₹800" }));
  expect(screen.getByText("Flat 4B, MG Road, Baner, Pune")).toBeInTheDocument();
  next();
  await waitFor(() => expect(screen.getByRole("region", { name: "Cart" })).toBeInTheDocument());
  expect(calls.find((c) => c.method === "PUT")!.body).toEqual({
    name: "Asha Rao", diet: "jain", allergens: ["dairy", "peanut"], city: "Pune", neighbourhood: "Baner",
    address_line: "Flat 4B, MG Road", default_budget: 800, onboarded: true,
  });
  expect(screen.getByText(/You're all set, Asha/)).toBeInTheDocument();
});
