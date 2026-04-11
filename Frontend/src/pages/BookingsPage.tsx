import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listMyBookings } from "../api/transport";
import { ApiError } from "../api/http";
import type { BookingMeOut } from "../api/types";
import { useAuth } from "../context/AuthContext";

export function BookingsPage() {
  const { user } = useAuth();
  const [rows, setRows] = useState<BookingMeOut[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    (async () => {
      try {
        const list = await listMyBookings();
        if (!cancelled) setRows(list);
      } catch (e) {
        if (!cancelled)
          setErr(e instanceof ApiError ? e.message : "Could not load bookings");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [user]);

  if (!user) {
    return (
      <p className="muted">
        <Link to="/login">Log in</Link> to see your bookings.
      </p>
    );
  }

  if (err) return <p className="error-banner">{err}</p>;
  if (!rows) return <p className="muted">Loading…</p>;

  return (
    <div className="page">
      <h1>My bookings</h1>
      {rows.length === 0 ? (
        <p className="muted">No bookings yet.</p>
      ) : (
        <ul className="card booking-list">
          {rows.map((b) => (
            <li key={b.id} className="booking-item booking-item--detail">
              <div className="booking-item__header">
                <strong>Ticket {b.ticket_code}</strong>
                <span className="muted">
                  {" "}
                  · ৳{b.total_amount} · {b.payment_status}
                </span>
              </div>
              <dl className="booking-item__grid">
                <div>
                  <dt>Customer</dt>
                  <dd>{b.customer_name || "—"}</dd>
                </div>
                <div>
                  <dt>Phone</dt>
                  <dd>{b.customer_phone || "—"}</dd>
                </div>
                <div>
                  <dt>Date</dt>
                  <dd>{b.travel_date}</dd>
                </div>
                <div>
                  <dt>Time</dt>
                  <dd>{b.start_time}</dd>
                </div>
                <div className="booking-item__span2">
                  <dt>Route</dt>
                  <dd>{b.route_label}</dd>
                </div>
                <div>
                  <dt>Course / bus no.</dt>
                  <dd>
                    {b.bus_number}
                    {b.bus_name ? (
                      <span className="muted small"> · {b.bus_name}</span>
                    ) : null}
                  </dd>
                </div>
                <div>
                  <dt>Seats</dt>
                  <dd>{b.lines.map((l) => l.seat_number).join(", ")}</dd>
                </div>
                {b.boarding_stop && b.alight_stop ? (
                  <div className="booking-item__span2">
                    <dt>Board → alight</dt>
                    <dd>
                      <span className="strong">{b.boarding_stop}</span> →{" "}
                      <span className="strong">{b.alight_stop}</span>
                    </dd>
                  </div>
                ) : null}
              </dl>
              <div className="muted small booking-item__footer">
                Booked {new Date(b.created_at).toLocaleString()}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
