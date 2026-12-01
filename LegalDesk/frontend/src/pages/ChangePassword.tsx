import { useState } from "react";
import type { FormEvent } from "react";
import { ApiError, endpoints } from "../api/client";
import { he } from "../i18n/he";

export function ChangePassword() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setDone(false);
    if (next !== confirm) {
      setError(he.changePassword.mismatch);
      return;
    }
    try {
      await endpoints.changeMyPassword(current, next);
      setCurrent("");
      setNext("");
      setConfirm("");
      setDone(true);
    } catch (err) {
      if (err instanceof ApiError && err.code === "invalid_current_password")
        setError(he.changePassword.wrongCurrent);
      else if (err instanceof ApiError && err.code === "validation_error") setError(err.message);
      else setError(he.genericError);
    }
  }

  const field = (label: string, value: string, set: (v: string) => void, auto: string) => (
    <label>
      {label}
      <input
        type="password"
        dir="ltr"
        autoComplete={auto}
        value={value}
        onChange={(e) => set(e.target.value)}
        required
        minLength={auto === "current-password" ? 1 : 12}
      />
    </label>
  );

  return (
    <section>
      <h1>{he.changePassword.title}</h1>
      <form className="card" onSubmit={onSubmit}>
        {field(he.changePassword.current, current, setCurrent, "current-password")}
        {field(he.changePassword.next, next, setNext, "new-password")}
        {field(he.changePassword.confirm, confirm, setConfirm, "new-password")}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {done && (
          <p role="status" className="notice">
            {he.changePassword.done}
          </p>
        )}
        <button type="submit">{he.save}</button>
      </form>
    </section>
  );
}
