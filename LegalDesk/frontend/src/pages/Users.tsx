import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, endpoints } from "../api/client";
import type { User } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { he } from "../i18n/he";

export function Users() {
  const { me, can } = useAuth();
  const [users, setUsers] = useState<User[] | null>(null);
  const [role, setRole] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    endpoints
      .listUsers({ role, status })
      .then(setUsers)
      .catch(() => setError(he.genericError));
  }, [role, status]);

  useEffect(load, [load]);

  async function toggle(u: User) {
    setError(null);
    try {
      if (u.status === "active") await endpoints.disableUser(u.id, u.version);
      else await endpoints.enableUser(u.id, u.version);
      load();
    } catch (err) {
      if (err instanceof ApiError && err.code === "stale_version") setError(he.users.stale);
      else if (err instanceof ApiError && err.status === 403) setError(he.genericError);
      else setError(he.genericError);
    }
  }

  // Partners can only be managed by partners; you cannot disable yourself.
  const canManage = (u: User) =>
    me !== null && u.id !== me.id && (u.role !== "managing_partner" || me.role === "managing_partner");

  return (
    <section>
      <header className="row">
        <h1>{he.users.title}</h1>
        {can("user.create") && (
          <Link className="button" to="/users/new">
            {he.users.add}
          </Link>
        )}
      </header>

      <div className="row filters">
        <label>
          {he.users.role}
          <select value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="">{he.users.all}</option>
            {Object.entries(he.roles).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          {he.users.status}
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">{he.users.all}</option>
            {Object.entries(he.status).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
      </div>

      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {users === null ? (
        <p className="muted">{he.loading}</p>
      ) : users.length === 0 ? (
        <p className="muted">{he.users.empty}</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>{he.users.fullName}</th>
              <th>{he.users.username}</th>
              <th>{he.users.role}</th>
              <th>{he.users.status}</th>
              <th>{he.users.actions}</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className={u.status === "disabled" ? "disabled" : undefined}>
                <td>{u.full_name}</td>
                <td dir="ltr" className="start">
                  {u.username}
                </td>
                <td>{he.roles[u.role]}</td>
                <td>{he.status[u.status]}</td>
                <td className="actions">
                  {(u.role !== "managing_partner" || me?.role === "managing_partner") && (
                    <Link to={`/users/${u.id}`}>{he.users.edit}</Link>
                  )}
                  {canManage(u) && (
                    <button type="button" className="link" onClick={() => toggle(u)}>
                      {u.status === "active" ? he.users.disable : he.users.enable}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
