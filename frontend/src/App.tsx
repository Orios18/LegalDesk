import { NavLink, Outlet, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { RequireAuth } from "./auth/RequireAuth";
import { RequirePermission } from "./auth/RequirePermission";
import { he } from "./i18n/he";
import { Assistant } from "./pages/Assistant";
import { Audit } from "./pages/Audit";
import { Case } from "./pages/Case";
import { Cases } from "./pages/Cases";
import { ChangePassword } from "./pages/ChangePassword";
import { Home } from "./pages/Home";
import { Login } from "./pages/Login";
import { UserForm } from "./pages/UserForm";
import { Users } from "./pages/Users";

function Layout() {
  const { me, can, signOut } = useAuth();
  return (
    <>
      <header className="topbar">
        <strong>{he.appName}</strong>
        <nav>
          <NavLink to="/" end>
            {he.nav.home}
          </NavLink>
          {can("case.read") && <NavLink to="/cases">{he.nav.cases}</NavLink>}
          {can("assistant.public_ask") && <NavLink to="/assistant">{he.nav.assistant}</NavLink>}
          {can("user.list") && <NavLink to="/users">{he.nav.users}</NavLink>}
          {can("audit.read") && <NavLink to="/audit">{he.nav.audit}</NavLink>}
          <NavLink to="/password">{he.nav.changePassword}</NavLink>
        </nav>
        <span className="who">
          {me?.full_name}
          <button type="button" className="secondary" onClick={signOut}>
            {he.nav.logout}
          </button>
        </span>
      </header>
      <main className="content">
        <Outlet />
      </main>
    </>
  );
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route index element={<Home />} />
        <Route
          path="users"
          element={
            <RequirePermission action="user.list">
              <Users />
            </RequirePermission>
          }
        />
        <Route
          path="users/new"
          element={
            <RequirePermission action="user.create">
              <UserForm />
            </RequirePermission>
          }
        />
        <Route
          path="users/:id"
          element={
            <RequirePermission action="user.read">
              <UserForm />
            </RequirePermission>
          }
        />
        <Route
          path="assistant"
          element={
            <RequirePermission action="assistant.public_ask">
              <Assistant />
            </RequirePermission>
          }
        />
        <Route
          path="cases"
          element={
            <RequirePermission action="case.read">
              <Cases />
            </RequirePermission>
          }
        />
        <Route
          path="cases/:caseId"
          element={
            <RequirePermission action="case.read">
              <Case />
            </RequirePermission>
          }
        />
        <Route path="password" element={<ChangePassword />} />
        <Route
          path="audit"
          element={
            <RequirePermission action="audit.read">
              <Audit />
            </RequirePermission>
          }
        />
      </Route>
    </Routes>
  );
}
