import { useAuth } from "../auth/AuthContext";
import { he } from "../i18n/he";

export function Home() {
  const { me } = useAuth();
  if (!me) return null;
  return (
    <section>
      <h1>{he.home.hello(me.full_name)}</h1>
      <p>
        {he.home.yourRole} <strong>{he.roles[me.role]}</strong>
      </p>
    </section>
  );
}
