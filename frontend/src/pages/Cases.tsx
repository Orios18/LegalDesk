import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { caseEndpoints, type CaseSummary } from "../api/client";
import { he } from "../i18n/he";

const t = he.cases;

export function Cases() {
  const [cases, setCases] = useState<CaseSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    caseEndpoints
      .list()
      .then(setCases)
      .catch(() => setError(he.genericError));
  }, []);

  if (error) return <p role="alert" className="error">{error}</p>;
  if (!cases) return <p>{he.loading}</p>;

  return (
    <section>
      <h1>{t.title}</h1>
      <p className="muted">{t.intro}</p>
      {cases.length === 0 ? (
        <p>{t.empty}</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>{t.caseId}</th>
              <th>{t.caseTitle}</th>
              <th>{t.lawyers}</th>
              <th>{t.documents}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {cases.map((c) => (
              <tr key={c.case_id}>
                <td>
                  <code dir="ltr">{c.case_id}</code>
                </td>
                <td>{c.title}</td>
                <td>{c.assigned_lawyers.join(", ")}</td>
                <td>{c.documents}</td>
                <td className="actions">
                  <Link to={`/cases/${c.case_id}`}>{t.open}</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
