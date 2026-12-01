import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { UserForm } from "../src/pages/UserForm";
import { he } from "../src/i18n/he";
import { adminMe, mockApi, partnerMe, renderWithAuth } from "./helpers";

const lawyer = {
  id: 7,
  full_name: "מיכל אברהם",
  username: "lawyer",
  role: "lawyer",
  status: "active",
  version: 3,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

function renderForm(me: object, patchStatus = 200) {
  mockApi((method, url) => {
    if (url === "/api/me") return { status: 200, body: me };
    if (method === "GET" && url === "/api/users/7") return { status: 200, body: lawyer };
    if (method === "PATCH")
      return patchStatus === 409
        ? { status: 409, body: { code: "stale_version", message: "x" } }
        : { status: 200, body: { ...lawyer, version: 4 } };
    return { status: 404 };
  });
  renderWithAuth(
    <Routes>
      <Route path="/users/:id" element={<UserForm />} />
    </Routes>,
    "/users/7",
  );
}

async function roleOptions() {
  const select = await screen.findByRole("combobox", { name: he.users.role });
  return within(select)
    .getAllByRole("option")
    .map((o) => o.getAttribute("value"));
}

describe("UserForm", () => {
  it("does not offer the managing-partner role to an admin", async () => {
    renderForm(adminMe);
    await screen.findByDisplayValue("מיכל אברהם");
    expect(await roleOptions()).toEqual(["admin", "lawyer"]);
  });

  it("offers the managing-partner role to a partner", async () => {
    renderForm(partnerMe);
    await screen.findByDisplayValue("מיכל אברהם");
    expect(await roleOptions()).toContain("managing_partner");
  });

  it("shows the reload message when someone else changed the user (409)", async () => {
    renderForm(adminMe, 409);
    const name = await screen.findByDisplayValue("מיכל אברהם");
    const user = userEvent.setup();
    await user.clear(name);
    await user.type(name, "מיכל כהן");
    await user.click(screen.getByRole("button", { name: he.save }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(he.users.stale);
    expect(within(alert).getByRole("button", { name: he.reload })).toBeInTheDocument();
  });
});
