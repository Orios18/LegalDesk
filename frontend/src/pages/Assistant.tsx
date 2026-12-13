import { useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import {
  ApiError,
  assistantEndpoints,
  type Answer,
  type AnswerPart,
  type AskScope,
  type AssistantScopes,
  type RetrievedPassage,
} from "../api/client";
import { he } from "../i18n/he";

const MAX_QUESTION = 1000;
const PUBLIC = "public";
const t = he.assistant;

function scopeFromValue(value: string): AskScope {
  return value === PUBLIC ? { kind: "public" } : { kind: "case", case_id: value };
}

function SourceBadge({ part }: { part: AnswerPart }) {
  const s = part.source;
  if (s.kind === "meeting") return <span className="badge source">{t.meetingSource}</span>;
  if ("url" in s) {
    return (
      <span className="badge source">
        {s.source_name} · {s.publisher}
        {s.section_title ? ` · ${s.section_title}` : ""} ·{" "}
        <a href={s.url} target="_blank" rel="noreferrer">
          {s.url}
        </a>
      </span>
    );
  }
  return (
    <span className="badge source">
      {s.doc_name} · {t.docType[s.doc_type] ?? s.doc_type} · {t.version} {s.version} ·{" "}
      {t.signature[s.signature_status]} · {t.page} {s.page} · {t.section} {s.section}
      <span className={`standing ${s.standing}`}>{t.standing[s.standing]}</span>
    </span>
  );
}

function PassageMeta({ p }: { p: RetrievedPassage }) {
  if (p.collection === "public") {
    return (
      <>
        {p.doc_name} · {p.publisher} · {p.section_title} · {t.accessed} {p.accessed} ·{" "}
        <a href={p.url ?? "#"} target="_blank" rel="noreferrer">
          {p.url}
        </a>
      </>
    );
  }
  return (
    <>
      {p.case_id} · {p.doc_name} · {t.docType[p.doc_type ?? ""] ?? p.doc_type} · {t.version}{" "}
      {p.version} · {t.signature[p.signature_status ?? ""]} · {t.page} {p.page} · {t.section}{" "}
      {p.section} ({p.section_title})
      {p.standing && <span className={`standing ${p.standing}`}>{t.standing[p.standing]}</span>}
      {p.superseded_by && (
        <span className="muted">
          {" "}
          · {t.supersededBy} {p.superseded_by}
        </span>
      )}
    </>
  );
}

function AnswerView({ answer }: { answer: Answer }) {
  return (
    <section className="card answer" aria-live="polite">
      <h2>{t.answer}</h2>
      {answer.parts.length === 0 && answer.not_found.length === 0 && <p>{t.nothing}</p>}
      <ol className="parts">
        {answer.parts.map((part, i) => (
          <li key={i} className={part.verified ? "part" : "part unverified"}>
            <p>{part.text}</p>
            <SourceBadge part={part} />
            <p className="quote">
              {t.quote} <q>{part.quote}</q>{" "}
              <span className={part.verified ? "flag ok" : "flag warn"}>
                {part.verified ? t.verified : t.unverified}
              </span>
            </p>
          </li>
        ))}
      </ol>
      {answer.not_found.length > 0 && (
        <div className="notice not-found">
          <strong>{t.notFound}</strong>
          <ul>
            {answer.not_found.map((n, i) => (
              <li key={i}>{n}</li>
            ))}
          </ul>
        </div>
      )}
      {answer.meeting && (
        <p className="meeting">
          <strong>{t.meeting}:</strong> {answer.meeting.display}{" "}
          <span className="muted">({answer.meeting.source})</span>
        </p>
      )}
      <details className="retrieved">
        <summary>{t.retrieved(answer.retrieved.length)}</summary>
        {answer.retrieved.length === 0 ? (
          <p>{t.noneRetrieved}</p>
        ) : (
          <ol>
            {answer.retrieved.map((p) => (
              <li key={p.passage_id}>
                <div className="meta">
                  <code dir="ltr">{p.passage_id}</code> · <PassageMeta p={p} />
                </div>
                <blockquote>{p.text}</blockquote>
              </li>
            ))}
          </ol>
        )}
      </details>
      {answer.model && <p className="muted">{t.model(answer.model)}</p>}
    </section>
  );
}

export function Assistant() {
  const [scopes, setScopes] = useState<AssistantScopes | null>(null);
  const [scope, setScope] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [params] = useSearchParams();
  const requestedCase = params.get("case");

  useEffect(() => {
    assistantEndpoints
      .scopes()
      .then((s) => {
        setScopes(s);
        const preselected = s.cases.find((c) => c.case_id === requestedCase)?.case_id;
        setScope(preselected ?? s.cases[0]?.case_id ?? (s.public ? PUBLIC : ""));
      })
      .catch(() => setError(he.genericError));
  }, [requestedCase]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!question.trim() || question.length > MAX_QUESTION || !scope) return;
    setBusy(true);
    setError(null);
    setAnswer(null);
    try {
      setAnswer(await assistantEndpoints.ask(scopeFromValue(scope), question.trim()));
    } catch (err) {
      const code = err instanceof ApiError ? err.code : "";
      setError(t.errors[code] ?? he.genericError);
    } finally {
      setBusy(false);
    }
  }

  if (!scopes) return error ? <p role="alert" className="error">{error}</p> : <p>{he.loading}</p>;
  const hasScopes = scopes.cases.length > 0 || scopes.public;
  const tooLong = question.length > MAX_QUESTION;

  return (
    <section className="assistant">
      <h1>{t.title}</h1>
      <p className="muted">{t.intro}</p>
      {!scopes.enabled && <p className="notice">{t.disabled}</p>}
      {!hasScopes ? (
        <p>{t.noScopes}</p>
      ) : (
        <form className="card" onSubmit={onSubmit}>
          <label>
            {t.scope}
            <select value={scope} onChange={(e) => setScope(e.target.value)}>
              {scopes.cases.map((c) => (
                <option key={c.case_id} value={c.case_id}>
                  {c.case_id} · {c.title}
                </option>
              ))}
              {scopes.public && <option value={PUBLIC}>{t.publicScope}</option>}
            </select>
          </label>
          <label>
            {t.question}
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              rows={3}
              aria-invalid={tooLong}
            />
          </label>
          <div className="row">
            <span className={tooLong ? "error-text" : "muted"}>
              {tooLong ? t.tooLong(MAX_QUESTION) : t.counter(question.length, MAX_QUESTION)}
            </span>
            <button type="submit" disabled={busy || !scopes.enabled || !question.trim() || tooLong}>
              {busy ? t.asking : t.ask}
            </button>
          </div>
        </form>
      )}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {answer && <AnswerView answer={answer} />}
    </section>
  );
}
