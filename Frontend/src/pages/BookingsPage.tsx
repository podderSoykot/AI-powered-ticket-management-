import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listMyBookings } from "../api/transport";
import { ApiError } from "../api/http";
import type { BookingOut } from "../api/types";
import { useAuth } from "../context/AuthContext";

export function BookingsPage() {
  const { user } = useAuth();
  const [rows, setRows] = useState<BookingOut[] | null>(null);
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
            <li key={b.id} className="booking-item">
              <div>
                <strong>Ticket {b.ticket_code.slice(0, 8)}…</strong>
                <span className="muted">
                  {" "}
                  Trip #{b.trip_id} · ৳{b.total_amount} · {b.payment_status}
                </span>
              </div>
              <div className="muted small">
                Seats: {b.lines.map((l) => l.seat_number).join(", ")} ·{" "}
                {new Date(b.created_at).toLocaleString()}
                {b.boarding_stop && b.alight_stop ? (
                  <>
                    {" "}
                    · <span className="strong">{b.boarding_stop}</span> →{" "}
                    <span className="strong">{b.alight_stop}</span>
                  </>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
