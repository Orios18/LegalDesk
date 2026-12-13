// Thin fetch wrapper (contracts/api.md). The session cookie is HttpOnly: this code never sees it.

export type Role = "managing_partner" | "admin" | "lawyer";
export type UserStatus = "active" | "disabled";

export interface Me {
  id: number;
  full_name: string;
  username: string;
  role: Role;
  permissions: string[];
}

export interface User {
  id: number;
  full_name: string;
  username: string;
  role: Role;
  status: UserStatus;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface AuditEntry {
  id: number;
  occurred_at: string;
  actor: { id: number; full_name: string } | null;
  attempted_username: string | null;
  action: string;
  outcome: string;
  target_type: string | null;
  target_id: string | null;
  details: Record<string, unknown>;
}

export interface AuditPage {
  items: AuditEntry[];
  page: number;
  page_size: number;
  total: number;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: unknown = null,
  ) {
    super(message);
  }
}

let onUnauthorized: () => void = () => {};

/** AuthContext registers this, so any 401 anywhere signs the user out of the UI. */
export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler;
}

export async function api<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    credentials: "include",
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = new ApiError(
      res.status,
      data?.code ?? "http_error",
      data?.message ?? res.statusText,
      data?.details ?? null,
    );
    if (res.status === 401 && path !== "/auth/login") onUnauthorized();
    throw err;
  }
  return data as T;
}

export const endpoints = {
  login: (username: string, password: string) =>
    api<Me>("POST", "/auth/login", { username, password }),
  logout: () => api<void>("POST", "/auth/logout"),
  me: () => api<Me>("GET", "/me"),
  changeMyPassword: (current_password: string, new_password: string) =>
    api<void>("POST", "/me/password", { current_password, new_password }),

  listUsers: (filters: { role?: string; status?: string } = {}) => {
    const q = new URLSearchParams(
      Object.entries(filters).filter(([, v]) => v) as [string, string][],
    );
    return api<User[]>("GET", `/users${q.size ? `?${q}` : ""}`);
  },
  getUser: (id: number) => api<User>("GET", `/users/${id}`),
  createUser: (body: {
    full_name: string;
    username: string;
    password: string;
    role: Role;
  }) => api<User>("POST", "/users", body),
  updateUser: (id: number, body: { version: number; full_name?: string; username?: string }) =>
    api<User>("PATCH", `/users/${id}`, body),
  changeRole: (id: number, version: number, role: Role) =>
    api<User>("POST", `/users/${id}/role`, { version, role }),
  disableUser: (id: number, version: number) =>
    api<User>("POST", `/users/${id}/disable`, { version }),
  enableUser: (id: number, version: number) =>
    api<User>("POST", `/users/${id}/enable`, { version }),
  resetPassword: (id: number, new_password: string) =>
    api<void>("POST", `/users/${id}/password`, { new_password }),

  audit: (params: Record<string, string | number | undefined>) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== "") q.set(k, String(v));
    return api<AuditPage>("GET", `/audit?${q}`);
  },
};
