import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach } from "vitest";
import { apiError, baseUser, mockApi, renderApp } from "../test-utils";

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const submitButton = () => screen.getByRole("button", { name: "Create account" });

function fillRegister(password = "tasty1234", confirm = "tasty1234") {
  type("Full name", "Asha Rao");
  type("Email", "asha@example.com");
  type("Password", password);
  type("Confirm password", confirm);
}

test("register: mismatched passwords block submit and show the mismatch", () => {
  mockApi({});
  renderApp("/register");
  fillRegister("tasty1234", "tasty12");
  expect(screen.getByText("Passwords don't match.")).toBeInTheDocument();
  expect(submitButton()).toBeDisabled();
  type("Confirm password", "tasty1234");
  expect(screen.getByText("Passwords match")).toBeInTheDocument();
  expect(submitButton()).toBeEnabled();
});

test("register: password checklist updates live", () => {
  mockApi({});
  renderApp("/register");
  const rule = (name: RegExp) => screen.getByText(name).closest("li")!;
  type("Password", "abc");
  expect(rule(/At least 8/)).toHaveAttribute("data-met", "false");
  expect(rule(/letter/)).toHaveAttribute("data-met", "true");
  expect(rule(/number/)).toHaveAttribute("data-met", "false");
  type("Password", "abcdefg1");
  expect(rule(/At least 8/)).toHaveAttribute("data-met", "true");
  expect(rule(/number/)).toHaveAttribute("data-met", "true");
  expect(screen.getByText("Good")).toBeInTheDocument();
});

test("register: submits the contract payload and continues to onboarding", async () => {
  const calls = mockApi({
    "POST /api/auth/signup": [201, { token: "tok", user: { ...baseUser, onboarded: false } }],
    "GET /api/me": [200, { ...baseUser, onboarded: false }],
  });
  renderApp("/register");
  fillRegister();
  fireEvent.click(submitButton());
  expect(await screen.findByRole("heading", { name: "Welcome, Asha" })).toBeInTheDocument();
  expect(calls.find((c) => c.url === "/api/auth/signup")!.body).toEqual({
    name: "Asha Rao", email: "asha@example.com", password: "tasty1234", confirm_password: "tasty1234",
  });
});

test("register: EMAIL_TAKEN is shown on the email field with a friendly message", async () => {
  mockApi({ "POST /api/auth/signup": apiError(409, "EMAIL_TAKEN", "Email taken", "email") });
  renderApp("/register");
  fillRegister();
  fireEvent.click(submitButton());
  expect(await screen.findByText(/already exists/)).toBeInTheDocument();
  expect(screen.queryByText(/EMAIL_TAKEN/)).toBeNull();
  expect(screen.getByLabelText("Email")).toHaveAttribute("aria-invalid", "true");
});

test("login: wrong credentials show a friendly error and stay on the page", async () => {
  mockApi({ "POST /api/auth/login": apiError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.") });
  renderApp("/login");
  type("Email", "asha@example.com");
  type("Password", "wrong-pass1");
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password.");
  expect(screen.getByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
});

test("login: empty fields show inline validation without calling the server", () => {
  const calls = mockApi({});
  renderApp("/login");
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(screen.getByText("Enter a valid email address.")).toBeInTheDocument();
  expect(screen.getByText("Enter your password.")).toBeInTheDocument();
  expect(calls).toHaveLength(0);
});

test("login: redirects back to the page the user wanted", async () => {
  mockApi({
    "GET /api/me": apiError(401, "UNAUTHORIZED", "x"),
    "POST /api/auth/login": [200, { token: "tok", user: baseUser }],
    "GET /health": [200, {}],
  });
  localStorage.clear();
  renderApp("/orders");
  type("Email", "asha@example.com");
  type("Password", "tasty1234");
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("heading", { name: "Your orders" })).toBeInTheDocument();
});

test("demo profile: one click signs in through /api/eval/token", async () => {
  const calls = mockApi({
    "POST /api/eval/token": [200, { token: "eval-token" }],
    "GET /api/me": [200, { ...baseUser, is_eval: true }],
    "GET /health": [200, {}],
  });
  renderApp("/login");
  fireEvent.click(screen.getByRole("button", { name: "Jain, No gluten, Mumbai" }));
  await waitFor(() => expect(localStorage.getItem("twiggy_token")).toBe("eval-token"));
  expect(calls.find((c) => c.url === "/api/eval/token")!.body).toEqual({ diet: "jain", allergens: ["gluten"], city: "Mumbai", budget: 500 });
  expect(await screen.findByText("1 allergen")).toBeInTheDocument();
  expect(within(document.body).queryByRole("heading", { name: /Welcome,/ })).toBeNull();
});

test("sign out then sign in starts at the chat, not at the page the user left", async () => {
  localStorage.setItem("twiggy_token", "tok");
  mockApi({
    "GET /api/me": [200, baseUser],
    "POST /api/auth/login": [200, { token: "tok2", user: baseUser }],
    "GET /health": [200, {}],
  });
  renderApp("/orders");
  fireEvent.click(await screen.findByRole("button", { name: "Account menu" }));
  fireEvent.click(screen.getByRole("menuitem", { name: "Sign out" }));
  type("Email", "asha@example.com");
  type("Password", "tasty1234");
  fireEvent.click(await screen.findByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("heading", { name: "Chat with Genie" })).toBeInTheDocument();
});
