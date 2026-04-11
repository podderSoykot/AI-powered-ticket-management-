import { NavLink, Outlet } from "react-router-dom";

const links = [
  { to: "/admin", label: "Dashboard", end: true },
  { to: "/admin/buses", label: "Buses" },
  { to: "/admin/routes", label: "Routes" },
  { to: "/admin/trips", label: "Trips" },
  { to: "/admin/bookings", label: "Bookings" },
  { to: "/admin/commission-payouts", label: "Commission payouts" },
  { to: "/admin/users", label: "Users" },
];

export function AdminLayout() {
  return (
    <div className="admin-two-col">
      <aside className="admin-sidebar card">
        <p className="admin-sidebar-title">Admin</p>
        <nav className="admin-nav">
          {links.map(({ to, label, end }) => (
            <NavLink key={to} to={to} end={end} className="admin-nav-link">
              {label}
            </NavLink>
          ))}
        </nav>
        <p className="muted small admin-sidebar-foot">
          <a href="http://127.0.0.1:8000/docs">OpenAPI docs</a>
        </p>
      </aside>
      <div className="admin-article">
        <Outlet />
      </div>
    </div>
  );
}
