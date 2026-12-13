import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { he } from "../src/i18n/he";
import { Case } from "../src/pages/Case";
import { Cases } from "../src/pages/Cases";
import { mockApi, renderWithAuth } from "./helpers";

const lawyerMe = {
  id: 3,
  full_name: "שי חדד",
  username: "lawyer",
  role: "lawyer",
  permissions: ["me.read", "case.read", "assistant.case_ask", "assistant.public_ask"],
};

const DETAIL = {
  case_id: "A-101",
  title: "תיק בדוי",
  assigned_lawyers: ["שי חדד"],
  meeting: { case_id: "A-101", status: "scheduled", display: "12.05.2030 10:00 (שעון ישראל)", source: "mcp:get_next_meeting" },
  documents: [
    {
      doc_id: "A-101-contract", name: "הסכם העסקה אישי", type: "contract", version: "1.0", signature_status: "signed",
      sections: [
        { passage_id: "A-101-contract#p2-s4", page: 2, section: "4", title: "הודעה מוקדמת",
          text: "תקופת ההודעה המוקדמת היא 30 ימים.", standing: "superseded", superseded_by: "A-101-addendum#p1-s2" },
      ],
    },
    {
      doc_id: "A-101-draft", name: "טיוטת הסכם", type: "draft", version: "טיוטה 0.3", signature_status: "unsigned",
      sections: [
        { passage_id: "A-101-draft#p2-s4", page: 2, section: "4", title: "הודעה מוקדמת",
          text: "תקופת ההודעה המוקדמת היא 60 ימים.", standing: "not_binding", superseded_by: null },
      ],
    },
  ],
};

function setup(path: string) {
  mockApi((_method, url) => {
    if (url === "/api/me") return { status: 200, body: lawyerMe };
    if (url === "/api/cases")
      return { status: 200, body: [{ case_id: "A-101", title: "תיק בדוי", assigned_lawyers: ["שי חדד"], documents: 3 }] };
    if (url === "/api/cases/A-101") return { status: 200, body: DETAIL };
    if (url === "/api/cases/B-202") return { status: 403, body: { code: "forbidden", message: "x" } };
    return { status: 404 };
  });
  renderWithAuth(
    <Routes>
      <Route path="/cases" element={<Cases />} />
      <Route path="/cases/:caseId" element={<Case />} />
    </Routes>,
    path,
  );
}

describe("Cases", () => {
  it("lists cases and opens one", async () => {
    setup("/cases");
    expect(await screen.findByText("תיק בדוי")).toBeInTheDocument();
    expect(screen.getByText("שי חדד")).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("link", { name: he.cases.open }));
    expect(await screen.findByText("12.05.2030 10:00 (שעון ישראל)", { exact: false })).toBeInTheDocument();
  });

  it("shows documents, standing and the ask link", async () => {
    setup("/cases/A-101");
    expect(await screen.findByText("תקופת ההודעה המוקדמת היא 30 ימים.")).toBeInTheDocument();
    expect(screen.getByText(he.assistant.standing.superseded)).toBeInTheDocument();
    expect(screen.getByText(he.assistant.standing.not_binding)).toBeInTheDocument();
    expect(screen.getByText("A-101-addendum#p1-s2")).toBeInTheDocument();
    expect(screen.getByText(he.cases.meetingSource, { exact: false })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: he.cases.ask })).toHaveAttribute("href", "/assistant?case=A-101");
  });

  it("explains a denied case", async () => {
    setup("/cases/B-202");
    expect(await screen.findByRole("alert")).toHaveTextContent(he.cases.forbidden);
  });
});
