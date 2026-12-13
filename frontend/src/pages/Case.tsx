import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, caseEndpoints, type CaseDetail } from "../api/client";
import { he } from "../i18n/he";

const t = he.cases;
const a = he.assistant;

export function Case() {
  const { caseId = "" } = useParams();
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setDetail(null);
    setError(null);
    caseEndpoints
      .get(caseId)
      .then(setDetail)
      .catch((err) => {
        const code = err instanceof ApiError ? err.code : "";
        setError(code === "forbidden" ? t.forbidden : code === "case_not_found" ? t.notFound : he.genericError);
      });
  }, [caseId]);

  if (error)
    return (
      <section>
        <p role="alert" className="error">
          {error}
        </p>
        <Link to="/cases">{t.back}</Link>
      </section>
    );
  if (!detail) return <p>{he.loading}</p>;

  return (
    <section className="case">
      <p>
        <Link to="/cases">{t.back}</Link>
      </p>
      <h1>
        <code dir="ltr">{detail.case_id}</code> · {detail.title}
      </h1>
      <p>
        <strong>{t.lawyers}:</strong> {detail.assigned_lawyers.join(", ")}
      </p>
      <div className="card meeting-card">
        <strong>{t.meeting}:</strong> {detail.meeting.display}
        <div className="muted">
          {t.meetingSource} · <code dir="ltr">{detail.meeting.source}</code>
        </div>
      </div>
      <p>
        <Link className="button" to={`/assistant?case=${detail.case_id}`}>
          {t.ask}
        </Link>
      </p>

      <h2>{t.docs}</h2>
      {detail.documents.map((doc) => (
        <article key={doc.doc_id} className="card doc">
          <h3>
            {doc.name}{" "}
            <span className="badge">
              {a.docType[doc.type] ?? doc.type} · {a.version} {doc.version} ·{" "}
              {a.signature[doc.signature_status]}
            </span>
          </h3>
          <details open={doc.type !== "draft"}>
            <summary>{t.sections(doc.sections.length)}</summary>
            <ol className="sections">
              {doc.sections.map((s) => (
                <li key={s.passage_id} className={`section ${s.standing}`}>
                  <div className="meta">
                    {a.page} {s.page} · {a.section} {s.section}: {s.title}
                    <span className={`standing ${s.standing}`}>{a.standing[s.standing]}</span>
                    {s.superseded_by && (
                      <span className="muted">
                        {" "}
                        · {a.supersededBy} <code dir="ltr">{s.superseded_by}</code>
                      </span>
                    )}
                  </div>
                  <blockquote>{s.text}</blockquote>
                </li>
              ))}
            </ol>
          </details>
        </article>
      ))}
    </section>
  );
}
