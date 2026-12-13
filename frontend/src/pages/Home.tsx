import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { he } from "../i18n/he";

export function Home() {
  const { me, can } = useAuth();
  if (!me) return null;
  return (
    <section>
      <h1>{he.home.hello(me.full_name)}</h1>
      <p>
        {he.home.yourRole} <strong>{he.roles[me.role]}</strong>
      </p>
      {can("assistant.public_ask") && (
        <p>
          <Link to="/assistant">{he.nav.assistant}</Link>
        </p>
      )}
    </section>
  );
}
