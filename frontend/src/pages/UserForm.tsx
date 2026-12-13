import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ApiError, endpoints } from "../api/client";
import type { Role, User } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { he } from "../i18n/he";

function messageFor(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.code === "stale_version") return he.users.stale;
    if (err.code === "username_taken") return he.users.taken;
    if (err.code === "validation_error" || err.code === "forbidden") return err.message;
  }
  return he.genericError;
}

export function UserForm() {
  const { id } = useParams();
  const isNew = id === undefined;
  const { me } = useAuth();
  const navigate = useNavigate();

  const [user, setUser] = useState<User | null>(null);
  const [fullName, setFullName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("lawyer");
  const [resetPw, setResetPw] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (isNew) return;
    endpoints
      .getUser(Number(id))
      .then((u) => {
        setUser(u);
        setFullName(u.full_name);
        setUsername(u.username);
        setRole(u.role);
      })
      .catch((err) => setError(messageFor(err)));
  }, [id, isNew]);

  // Only a managing partner may grant the managing-partner role (FR-012).
  const roleOptions = (Object.keys(he.roles) as Role[]).filter(
    (r) => r !== "managing_partner" || me?.role === "managing_partner",
  );
  const isSelf = user !== null && me !== null && user.id === me.id;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      if (isNew) {
        await endpoints.createUser({ full_name: fullName, username, password, role });
        navigate("/users");
        return;
      }
      if (!user) return;
      let current = user;
      if (fullName !== current.full_name || username !== current.username) {
        current = await endpoints.updateUser(current.id, {
          version: current.version,
          full_name: fullName,
          username,
        });
      }
      if (role !== current.role) {
        current = await endpoints.changeRole(current.id, current.version, role);
      }
      setUser(current);
      setNotice(he.users.saved);
    } catch (err) {
      setError(messageFor(err));
    }
  }

  async function onReset(e: FormEvent) {
    e.preventDefault();
    if (!user) return;
    setError(null);
    try {
      await endpoints.resetPassword(user.id, resetPw);
      setResetPw("");
      setNotice(he.users.passwordWasReset);
    } catch (err) {
      setError(messageFor(err));
    }
  }

  return (
    <section>
      <h1>{isNew ? he.users.newTitle : he.users.editTitle}</h1>
      <form className="card" onSubmit={onSubmit}>
        <label>
          {he.users.fullName}
          <input value={fullName} onChange={(e) => setFullName(e.target.value)} required minLength={2} maxLength={100} />
        </label>
        <label>
          {he.users.username}
          <input
            dir="ltr"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            pattern="[A-Za-z0-9._\-]{3,50}"
          />
        </label>
        {isNew && (
          <label>
            {he.users.initialPassword}
            <input
              type="password"
              dir="ltr"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={12}
            />
          </label>
        )}
        <label>
          {he.users.role}
          <select
            aria-label={he.users.role}
            value={role}
            onChange={(e) => setRole(e.target.value as Role)}
            disabled={isSelf}
          >
            {roleOptions.map((r) => (
              <option key={r} value={r}>
                {he.roles[r]}
              </option>
            ))}
          </select>
        </label>
        {error && (
          <p role="alert" className="error">
            {error}
            {error === he.users.stale && (
              <button type="button" className="link" onClick={() => window.location.reload()}>
                {he.reload}
              </button>
            )}
          </p>
        )}
        {notice && (
          <p role="status" className="notice">
            {notice}
          </p>
        )}
        <div className="row">
          <button type="submit">{he.save}</button>
          <button type="button" className="secondary" onClick={() => navigate("/users")}>
            {he.back}
          </button>
        </div>
      </form>

      {!isNew && user && !isSelf && (
        <form className="card" onSubmit={onReset}>
          <h2>{he.users.resetPassword}</h2>
          <label>
            {he.users.newPassword}
            <input
              type="password"
              dir="ltr"
              autoComplete="new-password"
              value={resetPw}
              onChange={(e) => setResetPw(e.target.value)}
              required
              minLength={12}
            />
          </label>
          <button type="submit">{he.users.resetPassword}</button>
        </form>
      )}
    </section>
  );
}
