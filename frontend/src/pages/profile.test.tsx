import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import { baseUser, mockApi, renderApp, type Handler } from "../test-utils";
vi.mock("../api/sse", () => ({ connectEvents: vi.fn(() => () => {}) }));
function setup(put: Handler) {
  localStorage.setItem("twiggy_token", "t");
  let me = baseUser;
  const calls = mockApi({
    "GET /api/me": () => [200, me],
    "GET /api/neighbourhoods": [200, { neighbourhoods: [{ name: "Koregaon Park", lat: 0, lng: 0, is_central: true }, { name: "Baner", lat: 0, lng: 0, is_central: false }] }],
    "PUT /api/profile": (body) => {
      const reply = typeof put === "function" ? put(body) : put;
      if (reply[0] === 200) me = { ...me, ...body };
      return reply;
    },
  });
  renderApp("/profile");
  return calls;
}
const saveBar = () => screen.queryByRole("region", { name: "Unsaved changes" });
const nameInput = () => screen.findByLabelText("Full name");
afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});
test("the save bar appears only with unsaved changes; Discard restores the saved values", async () => {
  setup([200, {}]);
  const name = await nameInput();
  expect(saveBar()).toBeNull();
  fireEvent.change(name, { target: { value: "Asha R" } });
  expect(saveBar()).not.toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Discard" }));
  expect(saveBar()).toBeNull();
  expect(name).toHaveValue("Asha Rao");
});
test("saving sends the profile, shows a toast and hides the bar", async () => {
  const calls = setup([200, {}]);
  fireEvent.change(await nameInput(), { target: { value: "Asha Rao Iyer" } });
  fireEvent.click(screen.getByRole("button", { name: "₹800" }));
  fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
  expect(await screen.findByText(/Profile saved/)).toBeInTheDocument();
  await waitFor(() => expect(saveBar()).toBeNull());
  const put = calls.find((c) => c.method === "PUT")!;
  expect(put.body).toMatchObject({ name: "Asha Rao Iyer", default_budget: 800, allergens: ["peanut"], neighbourhood: "Koregaon Park" });
  expect(await screen.findByRole("heading", { name: "Asha Rao Iyer" })).toBeInTheDocument();
});
test("a field error from the server is shown on that field and the bar stays", async () => {
  setup([422, { error: { code: "VALIDATION_ERROR", message: "Name must be 2 to 80 characters.", details: { field: "name" } } }]);
  fireEvent.change(await nameInput(), { target: { value: "Asha Rao Iyer" } });
  fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
  expect(await screen.findByText("Name must be 2 to 80 characters.")).toBeInTheDocument();
  expect(saveBar()).not.toBeNull();
});
test("client-side validation blocks an empty name without calling the API", async () => {
  const calls = setup([200, {}]);
  fireEvent.change(await nameInput(), { target: { value: " " } });
  fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
  expect(await screen.findByText(/Enter your name/)).toBeInTheDocument();
  expect(calls.some((c) => c.method === "PUT")).toBe(false);
});
