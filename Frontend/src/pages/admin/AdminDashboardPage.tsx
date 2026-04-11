import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchDashboard } from "../../api/admin";
import { ApiError } from "../../api/http";
import type { DashboardResponse } from "../../api/types";

export function AdminDashboardPage() {
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const d = await fetchDashboard();
        if (!cancelled) setData(d);
      } catch (e) {
        if (!cancelled)
          setErr(e instanceof ApiError ? e.message : "Could not load dashboard");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  if (err) return <p className="error-banner">{err}</p>;
  if (!data) return <p className="muted">Loading dashboard…</p>;

  const t = data.transport;
  return (
    <div className="page admin-page">
      <h1>Operations dashboard</h1>
      <p className="muted">
        Quick links: <Link to="/admin/buses">Buses</Link> ·{" "}
        <Link to="/admin/routes">Routes</Link> · <Link to="/admin/trips">Trips</Link> ·{" "}
        <Link to="/admin/bookings">Bookings</Link> ·{" "}
        <Link to="/admin/commission-payouts">Commission payouts</Link> ·{" "}
        <Link to="/admin/users">Users</Link>
      </p>
      <div className="stat-grid">
        <div className="stat-card">
          <span className="stat-label">Support tickets</span>
          <strong className="stat-value">{data.total_tickets}</strong>
          <span className="muted small">
            {data.open_tickets} open · {data.high_priority_tickets} high priority
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Users</span>
          <strong className="stat-value">{data.users.total}</strong>
          <span className="muted small">
            {data.users.admins} admin · {data.users.agents} agent · {data.users.customers}{" "}
            customer
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Buses / routes / trips</span>
          <strong className="stat-value">
            {t.buses} / {t.routes} / {t.trips}
          </strong>
          <span className="muted small">{t.upcoming_trips} upcoming trips</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Bookings (7d)</span>
          <strong className="stat-value">{t.bookings_last_7_days}</strong>
          <span className="muted small">{t.bookings} total bookings</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Revenue (BDT)</span>
          <strong className="stat-value">{t.total_revenue_bdt.toLocaleString()}</strong>
        </div>
      </div>

      {data.ticket_insights ? (
        <section className="card ticket-insights" style={{ marginTop: "1.5rem" }}>
          <h2>Support ticket insights (AI)</h2>
          <div className="ticket-insights-grid">
            <div>
              <h3 className="muted small">By department queue</h3>
              <ul className="insight-list">
                {Object.entries(data.ticket_insights.by_department)
                  .sort((a, b) => b[1] - a[1])
                  .map(([k, v]) => (
                    <li key={k}>
                      <span>{k}</span> <strong>{v}</strong>
                    </li>
                  ))}
              </ul>
            </div>
            <div>
              <h3 className="muted small">By sentiment</h3>
              <ul className="insight-list">
                {Object.entries(data.ticket_insights.by_sentiment)
                  .sort((a, b) => b[1] - a[1])
                  .map(([k, v]) => (
                    <li key={k}>
                      <span>{k}</span> <strong>{v}</strong>
                    </li>
                  ))}
              </ul>
            </div>
          </div>
        </section>
      ) : null}
    </div>
  );
}
