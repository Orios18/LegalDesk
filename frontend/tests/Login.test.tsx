import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { Login } from "../src/pages/Login";
import { he } from "../src/i18n/he";
import { mockApi, renderWithAuth } from "./helpers";

function setup(loginStatus: number) {
  mockApi((method, url) => {
    if (url === "/api/me") return { status: 401, body: { code: "not_authenticated" } };
    if (method === "POST" && url === "/api/auth/login")
      return { status: loginStatus, body: { code: loginStatus === 429 ? "rate_limited" : "invalid_credentials" } };
    return { status: 404 };
  });
  renderWithAuth(<Login />, "/login");
}

async function submit() {
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText(he.login.username), "lawyer");
  await user.type(screen.getByLabelText(he.login.password), "wrong-password");
  await user.click(screen.getByRole("button", { name: he.login.submit }));
}

describe("Login", () => {
  it("renders in Hebrew inside an RTL document", async () => {
    document.documentElement.dir = "rtl";
    setup(401);
    expect(await screen.findByRole("heading", { name: he.login.title })).toBeInTheDocument();
    expect(document.documentElement.dir).toBe("rtl");
  });

  it("shows the generic error on 401 and clears the password", async () => {
    setup(401);
    await submit();
    expect(await screen.findByRole("alert")).toHaveTextContent(he.login.invalid);
    expect(screen.getByLabelText(he.login.password)).toHaveValue("");
  });

  it("shows the rate-limit message on 429", async () => {
    setup(429);
    await submit();
    expect(await screen.findByRole("alert")).toHaveTextContent(he.login.rateLimited);
  });
});
