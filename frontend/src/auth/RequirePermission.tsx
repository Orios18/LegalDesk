import { Navigate } from "react-router-dom";
import type { ReactNode } from "react";
import { useAuth } from "./AuthContext";

/** Hides a screen the user has no permission for. Display only; the server still decides. */
export function RequirePermission({ action, children }: { action: string; children: ReactNode }) {
  const { can } = useAuth();
  if (!can(action)) return <Navigate to="/" replace />;
  return <>{children}</>;
}
