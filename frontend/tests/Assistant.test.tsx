import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { Answer } from "../src/api/client";
import { he } from "../src/i18n/he";
import { Assistant } from "../src/pages/Assistant";
import { mockApi, renderWithAuth } from "./helpers";

const t = he.assistant;
const lawyerMe = {
  id: 3,
  full_name: "מיכל אברהם",
  username: "lawyer",
  role: "lawyer",
  permissions: ["me.read", "assistant.case_ask", "assistant.public_ask"],
};

const ANSWER: Answer = {
  scope: { kind: "case", case_id: "A-101" },
  parts: [
    {
      text: "תקופת ההודעה המוקדמת היא 45 ימים.",
      quote: "תקופת ההודעה המוקדמת תהיה 45 ימים",
      verified: true,
      source: {
        kind: "passage",
        passage_id: "A-101-addendum#p1-s2",
        case_id: "A-101",
        doc_name: "נספח מס' 1 להסכם העסקה",
        doc_type: "addendum",
        version: "1.0",
        signature_status: "signed",
        page: 1,
        section: "2",
        section_title: "תיקון לסעיף 4 בחוזה",
        standing: "governing",
        superseded_by: null,
      },
    },
    {
      text: "הפגישה הבאה נקבעה ל-13.05.2030.",
      quote: "13.05.2030",
      verified: false,
      source: { kind: "meeting", tool: "get_next_meeting" },
    },
  ],
  not_found: ["לא נמצא מקור בנושא תנאי התשלום."],
  meeting: {
    case_id: "A-101",
    status: "scheduled",
    display: "12.05.2030 10:00 (שעון ישראל)",
    source: "mcp:get_next_meeting",
  },
  retrieved: [
    {
      passage_id: "A-101-contract#p2-s4",
      collection: "case",
      case_id: "A-101",
      doc_name: "הסכם העסקה אישי",
      doc_type: "contract",
      version: "1.0",
      signature_status: "signed",
      page: 2,
      section: "4",
      section_title: "הודעה מוקדמת",
      standing: "superseded",
      superseded_by: "A-101-addendum#p1-s2",
      url: null,
      publisher: null,
      accessed: null,
      text: "תקופת ההודעה המוקדמת היא 30 ימים.",
    },
  ],
  model: "claude-opus-5-5",
};

function setup(enabled = true) {
  const asked: unknown[] = [];
  mockApi((method, url, body) => {
    if (url === "/api/me") return { status: 200, body: lawyerMe };
    if (url === "/api/assistant/scopes")
      return {
        status: 200,
        body: { enabled, cases: [{ case_id: "A-101", title: "תיק בדוי" }], public: true },
      };
    if (method === "POST" && url === "/api/assistant/ask") {
      asked.push(body);
      return { status: 200, body: ANSWER };
    }
    return { status: 404 };
  });
  renderWithAuth(<Assistant />, "/assistant");
  return asked;
}

describe("Assistant", () => {
  it("asks in the chosen scope and shows sourced parts", async () => {
    const asked = setup();
    const user = userEvent.setup();
    const picker = await screen.findByLabelText(t.scope);
    expect(within(picker).getByRole("option", { name: t.publicScope })).toBeInTheDocument();
    await user.type(screen.getByLabelText(t.question), "מה תקופת ההודעה?");
    await user.click(screen.getByRole("button", { name: t.ask }));

    expect(await screen.findByText("תקופת ההודעה המוקדמת היא 45 ימים.")).toBeInTheDocument();
    expect(asked).toEqual([{ scope: { kind: "case", case_id: "A-101" }, question: "מה תקופת ההודעה?" }]);
    expect(screen.getByText(/נספח מס' 1 להסכם העסקה · נספח · גרסה 1.0 · חתום · עמוד 1 · סעיף 2/)).toBeInTheDocument();
    expect(screen.getByText(t.meetingSource)).toBeInTheDocument();
    expect(screen.getByText(t.verified)).toBeInTheDocument();
    expect(screen.getByText(t.unverified)).toBeInTheDocument();
    expect(screen.getByText("לא נמצא מקור בנושא תנאי התשלום.")).toBeInTheDocument();
    expect(screen.getByText(t.retrieved(1))).toBeInTheDocument();
    expect(screen.getByText("תקופת ההודעה המוקדמת היא 30 ימים.")).toBeInTheDocument();
    expect(screen.getAllByText(t.standing.superseded).length).toBeGreaterThan(0);
  });

  it("disables asking when no key is configured", async () => {
    setup(false);
    expect(await screen.findByText(t.disabled)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: t.ask })).toBeDisabled();
  });
});
