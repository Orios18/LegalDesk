import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider } from "../src/auth/AuthContext";

type Handler = (method: string, url: string, body: unknown) => { status: number; body?: unknown };

/** Replaces fetch with a small router of fake API responses. */
export function mockApi(handler: Handler) {
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    const res = handler(init?.method ?? "GET", url, body);
    return new Response(res.status === 204 ? null : JSON.stringify(res.body ?? {}), {
      status: res.status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

export function renderWithAuth(ui: ReactElement, path = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>,
  );
}

export const adminMe = {
  id: 2,
  full_name: "יוסי מזרחי",
  username: "admin",
  role: "admin",
  permissions: ["me.read", "user.create", "user.list", "user.read", "user.role_change", "user.update"],
};

export const partnerMe = { ...adminMe, id: 1, full_name: "דנה לוי", username: "partner", role: "managing_partner" };
