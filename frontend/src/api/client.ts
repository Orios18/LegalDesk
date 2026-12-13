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

// ---------------------------------------------------------------- assistant (feature 002)

export type AskScope = { kind: "case"; case_id: string } | { kind: "public" };

export interface AssistantScopes {
  enabled: boolean;
  cases: { case_id: string; title: string }[];
  public: boolean;
}

export type Standing = "governing" | "superseded" | "not_binding";

export interface CasePassageSource {
  kind: "passage";
  passage_id: string;
  case_id: string;
  doc_name: string;
  doc_type: string;
  version: string;
  signature_status: "signed" | "unsigned";
  page: number;
  section: string;
  section_title: string | null;
  standing: Standing;
  superseded_by: string | null;
}

export interface PublicPassageSource {
  kind: "passage";
  passage_id: string;
  source_name: string;
  publisher: string;
  url: string;
  accessed: string;
  section_title: string | null;
}

export type AnswerSource = CasePassageSource | PublicPassageSource | { kind: "meeting"; tool: string };

export interface AnswerPart {
  text: string;
  quote: string;
  verified: boolean;
  source: AnswerSource;
}

export interface MeetingResult {
  case_id: string;
  status: "scheduled" | "none" | "unknown_case" | "unavailable";
  start?: string;
  timezone?: string;
  display: string;
  source: string;
}

export interface RetrievedPassage {
  passage_id: string;
  collection: "case" | "public";
  case_id: string | null;
  doc_name: string;
  doc_type: string | null;
  version: string | null;
  signature_status: string | null;
  page: number | null;
  section: string | null;
  section_title: string | null;
  standing: Standing | null;
  superseded_by: string | null;
  url: string | null;
  publisher: string | null;
  accessed: string | null;
  text: string;
}

export interface Answer {
  scope: AskScope;
  parts: AnswerPart[];
  not_found: string[];
  meeting: MeetingResult | null;
  retrieved: RetrievedPassage[];
  model: string | null;
}

export const assistantEndpoints = {
  scopes: () => api<AssistantScopes>("GET", "/assistant/scopes"),
  ask: (scope: AskScope, question: string) =>
    api<Answer>("POST", "/assistant/ask", { scope, question }),
};

// ---------------------------------------------------------------- cases overview (002, US6)

export interface CaseSummary {
  case_id: string;
  title: string;
  assigned_lawyers: string[];
  documents: number;
}

export interface CaseSection {
  passage_id: string;
  page: number;
  section: string;
  title: string | null;
  text: string;
  standing: Standing;
  superseded_by: string | null;
}

export interface CaseDocument {
  doc_id: string;
  name: string;
  type: string;
  version: string;
  signature_status: "signed" | "unsigned";
  sections: CaseSection[];
}

export interface CaseDetail {
  case_id: string;
  title: string;
  assigned_lawyers: string[];
  documents: CaseDocument[];
  meeting: MeetingResult;
}

export const caseEndpoints = {
  list: () => api<CaseSummary[]>("GET", "/cases"),
  get: (caseId: string) => api<CaseDetail>("GET", `/cases/${encodeURIComponent(caseId)}`),
};
