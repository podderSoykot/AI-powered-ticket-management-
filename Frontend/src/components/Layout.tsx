import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export function Layout() {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const wideMain = pathname.startsWith("/admin");

  return (
    <div className="app-shell">
      <header className="top-nav">
        <Link to="/" className="brand">
          <span className="brand-mark" />
          BusTickets
        </Link>
        <nav className="nav-links">
          <NavLink to="/" end>
            Search
          </NavLink>
          <NavLink to="/support-assistant">Assistant</NavLink>
          {user && (
            <>
              <NavLink to="/bookings">My bookings</NavLink>
              <NavLink to="/profile">Profile</NavLink>
            </>
          )}
          {user?.role === "admin" && (
            <NavLink to="/admin">Admin</NavLink>
          )}
          {(user?.role === "agent" || user?.role === "admin") && (
            <>
              <NavLink to="/agent/desk">Agent desk</NavLink>
              <NavLink to="/agent/account">Account</NavLink>
            </>
          )}
        </nav>
        <div className="nav-auth">
          {user ? (
            <>
              <Link to="/profile" className="user-pill" title={`Profile — ${user.email}`}>
                {user.full_name}
                <small>{user.role}</small>
              </Link>
              <button type="button" className="btn ghost" onClick={() => logout()}>
                Log out
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="btn ghost">
                Log in
              </Link>
              <Link to="/register" className="btn primary">
                Sign up
              </Link>
            </>
          )}
        </div>
      </header>
      <main className={wideMain ? "main-content main-wide" : "main-content"}>
        <Outlet />
      </main>
      <footer className="site-footer">
        API docs: <a href="http://127.0.0.1:8000/docs">/docs</a> · Dev proxy{" "}
        <code>/api</code> → FastAPI
      </footer>
    </div>
  );
}
