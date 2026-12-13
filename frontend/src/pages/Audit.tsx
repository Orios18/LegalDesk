import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { endpoints } from "../api/client";
import type { AuditEntry, AuditPage, User } from "../api/client";
import { he } from "../i18n/he";

const fmt = new Intl.DateTimeFormat("he-IL", { dateStyle: "short", timeStyle: "medium" });

function actorLabel(e: AuditEntry): string {
  if (e.actor) return e.actor.full_name;
  if (e.attempted_username) return he.audit.unknownCaller(e.attempted_username);
  return he.audit.system;
}

/** Date input (yyyy-mm-dd) → ISO time at the start or end of that local day. */
function dayBound(day: string, end: boolean): string | undefined {
  if (!day) return undefined;
  const d = new Date(`${day}T00:00:00`);
  if (end) d.setDate(d.getDate() + 1);
  return d.toISOString();
}

export function Audit() {
  const [data, setData] = useState<AuditPage | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [actorId, setActorId] = useState("");
  const [action, setAction] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState(false);

  const load = useCallback(
    (p: number) => {
      setError(false);
      endpoints
        .audit({
          actor_id: actorId || undefined,
          action: action || undefined,
          from: dayBound(from, false),
          to: dayBound(to, true),
          page: p,
        })
        .then((d) => {
          setData(d);
          setPage(p);
        })
        .catch(() => setError(true));
    },
    [actorId, action, from, to],
  );

  useEffect(() => {
    load(1);
    endpoints.listUsers().then(setUsers).catch(() => setUsers([]));
    // Load once on entry; later loads come from the filter form and the pager.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function onFilter(e: FormEvent) {
    e.preventDefault();
    load(1);
  }

  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <section>
      <h1>{he.audit.title}</h1>
      <form className="row filters" onSubmit={onFilter}>
        <label>
          {he.audit.filterActor}
          <select value={actorId} onChange={(e) => setActorId(e.target.value)}>
            <option value="">{he.users.all}</option>
            {users.map((u) => (
              <option key={u.id} value={u.id}>
                {u.full_name}
              </option>
            ))}
          </select>
        </label>
        <label>
          {he.audit.filterAction}
          <select value={action} onChange={(e) => setAction(e.target.value)}>
            <option value="">{he.users.all}</option>
            {Object.entries(he.audit.actions).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          {he.audit.from}
          <input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
        </label>
        <label>
          {he.audit.to}
          <input type="date" value={to} onChange={(e) => setTo(e.target.value)} />
        </label>
        <button type="submit">{he.audit.apply}</button>
      </form>

      {error && (
        <p role="alert" className="error">
          {he.genericError}
        </p>
      )}
      {data === null ? (
        <p className="muted">{he.loading}</p>
      ) : data.items.length === 0 ? (
        <p className="muted">{he.audit.empty}</p>
      ) : (
        <>
          <table>
            <thead>
              <tr>
                <th>{he.audit.time}</th>
                <th>{he.audit.actor}</th>
                <th>{he.audit.action}</th>
                <th>{he.audit.target}</th>
                <th>{he.audit.outcome}</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((e) => (
                <tr key={e.id} className={e.outcome !== "success" ? "flagged" : undefined}>
                  <td>{fmt.format(new Date(e.occurred_at))}</td>
                  <td>{actorLabel(e)}</td>
                  <td>{he.audit.actions[e.action] ?? e.action}</td>
                  <td dir="ltr" className="start">
                    {e.target_type ? `${e.target_type} #${e.target_id}` : "—"}
                  </td>
                  <td>{he.audit.outcomes[e.outcome] ?? e.outcome}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <nav className="row pager" aria-label="pagination">
            <button type="button" disabled={page <= 1} onClick={() => load(page - 1)}>
              {he.audit.prev}
            </button>
            <span>{he.audit.page(page, pages)}</span>
            <button type="button" disabled={page >= pages} onClick={() => load(page + 1)}>
              {he.audit.next}
            </button>
          </nav>
        </>
      )}
    </section>
  );
}
