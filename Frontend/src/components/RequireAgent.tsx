import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

/** Counter / field sales (agent or admin for testing). */
export function RequireAgent() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="page">
        <p className="muted">Loading…</p>
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace state={{ staff: true }} />;
  if (user.role !== "agent" && user.role !== "admin") {
    return <Navigate to="/" replace />;
  }
  return <Outlet />;
}
